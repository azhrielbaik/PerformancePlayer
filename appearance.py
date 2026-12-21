"""Local OSNet descriptors and conservative jersey digit matching."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import hashlib

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw, ImageFont

from pipeline import ROOT, frames

MODEL=ROOT/'models/osnet.onnx'
SHA='e78604f4ccda49b8f41cd0f8f7303800ce75d2361895ebb0729513c1bf53d277'


def installed(path=MODEL):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==SHA


def setup():
    if installed():
        return
    import subprocess
    temp=MODEL.with_suffix('.download')
    subprocess.run(['curl.exe','--fail','--location','--retry','2','--max-time','90',
                    'https://huggingface.co/anriha/osnet_x0_25_msmt17/resolve/main/osnet_x0_25_msmt17.onnx',
                    '-o',str(temp)],check=True)
    if not installed(temp):
        raise ValueError('Checksum OSNet tidak sesuai.')
    temp.replace(MODEL)


@lru_cache(maxsize=1)
def network():
    if not installed():
        raise ValueError('Model OSNet tidak tersedia atau rusak. Jalankan Mulai.bat.')
    options=ort.SessionOptions()
    options.intra_op_num_threads=3
    return ort.InferenceSession(str(MODEL),options,providers=['CPUExecutionProvider'])


def describe(images):
    # This export requires exactly 16 RGB inputs in NCHW order.
    batch=np.zeros((16,3,256,128),np.float32)
    for i,crop in enumerate(images):
        rgb=cv2.resize(crop,(128,256)).astype(np.float32)/255.
        batch[i]=((rgb-[.485,.456,.406])/[.229,.224,.225]).transpose(2,0,1)
    features=network().run(['output'],{'input':batch})[0][:len(images)]
    return features/np.maximum(1e-8,np.linalg.norm(features,axis=1,keepdims=True))


def glyph(mask):
    x,y,w,h=cv2.boundingRect(mask)
    return cv2.resize(mask[y:y+h,x:x+w],(18,30),interpolation=cv2.INTER_AREA).astype(float)/255


@lru_cache(maxsize=1)
def alphabet():
    result=[]
    for n in range(10):
        examples=[]
        for family in ['inter.ttf','plus-jakarta-sans.ttf']:
            for weight in ['Regular','Bold','ExtraBold']:
                font=ImageFont.truetype(str(ROOT/'pitchtrack/dist'/family),58)
                font.set_variation_by_name(weight)
                canvas=Image.new('L',(90,90))
                ImageDraw.Draw(canvas).text((45,45),str(n),font=font,anchor='mm',fill=255)
                examples.append(glyph(np.asarray(canvas)))
        for face in [cv2.FONT_HERSHEY_SIMPLEX,cv2.FONT_HERSHEY_DUPLEX]:
            for thickness in (3,6,9):
                mask=np.zeros((80,80),np.uint8)
                cv2.putText(mask,str(n),(10,60),face,2,255,thickness)
                examples.append(glyph(mask))
        result.append(examples)
    return np.array(result)


def jersey(crop):
    h,w=crop.shape[:2]
    if h<60 or w<22:
        return None
    gray=cv2.cvtColor(crop[int(.17*h):int(.59*h),int(.11*w):int(.89*w)],cv2.COLOR_RGB2GRAY)
    if int(gray.max())-int(gray.min())<50:
        return None
    small=h<96
    if h<150:
        gray=cv2.resize(gray,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
        h*=3
    # Independent thresholding passes count as at most one vote for this frame.
    sharp=cv2.addWeighted(gray,1.7,cv2.GaussianBlur(gray,(0,0),1.6),-.7,0)
    readings=[read_digits(view,h) for view in (gray,sharp,cv2.equalizeHist(gray))]
    votes=Counter(v for v in readings if v is not None)
    if len(votes)==1:
        number,count=votes.most_common(1)[0]
        if count>=2 or (not small and len(number)==2):
            return number
    return None


def read_digits(gray,h):
    _,mask=cv2.threshold(gray,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    for ink in (mask,255-mask):
        count,labels,stats,_=cv2.connectedComponentsWithStats(ink)
        marks=[]
        uncertain=[]
        for k in range(1,count):
            x,y,a,b,area=stats[k]
            if x<=0 or y<=0 or x+a>=ink.shape[1] or y+b>=ink.shape[0]:
                continue
            if not (.115*h<=b<=.34*h and .14<a/b<.92 and .16<area/(a*b)<.87):
                continue
            digit=glyph(np.uint8(labels==k)*255)
            errors=np.abs(alphabet()-digit).mean(axis=(2,3)).min(axis=1)
            best,next_best=np.argsort(errors)[:2]
            if errors[best]<.17 and errors[next_best]-errors[best]>.032:
                marks.append((x,y,a,b,str(best)))
            else:
                uncertain.append((y,b))
        if len(marks) not in (1,2):
            continue
        marks.sort()
        x,y,a,b,_=marks[0]
        u,v,c,d,_=marks[-1]
        if any(abs(y-j)<.25*b and abs(b-height)<.3*b for j,height in uncertain):
            continue
        if len(marks)==2 and u<x+a-1:
            continue
        if abs(y-v)>.21*b or abs(b-d)>.25*b or u-x-a>.48*b:
            continue
        if abs((x+u+c)/2-ink.shape[1]/2)>.18*ink.shape[1]:
            continue
        return ''.join(mark[4] for mark in marks)
    return None


def consensus(votes):
    if not votes:
        return None
    value,n=Counter(votes).most_common(1)[0]
    return value if n>=3 and n>=len(votes)*.75 else None


def gallery(samples):
    """Robust pooling with per-view similarity and chronological boundary descriptors."""
    matrix=np.stack([v for _,v in samples])
    affinity=matrix@matrix.T
    agreement=np.median(affinity,axis=1)
    keep=agreement>=max(.55,float(agreement.max())-.12)
    keep[agreement.argmax()]=True
    def unit(v):
        return v/max(1e-8,np.linalg.norm(v))
    centre=unit(np.average(matrix[keep],axis=0,weights=np.maximum(.01,agreement[keep])**2))
    return dict(centre=centre,views=matrix[keep],head=unit(matrix[:2].mean(axis=0)),
                tail=unit(matrix[-2:].mean(axis=0)),consistency=float(np.median(matrix@centre)),
                frames=[n for n,_ in samples],allViews=matrix)


def similarity(left,right):
    if not isinstance(left,dict):
        return float(np.clip(left@right,0,1))
    pairs=left['views']@right['views'].T
    mutual=.5*(np.median(pairs.max(axis=0))+np.median(pairs.max(axis=1)))
    score=.45*(left['centre']@right['centre'])+.30*mutual+.25*(left['tail']@right['head'])
    return float(np.clip(score,0,1))


def extract(source,meta,selected,output,progress):
    """Store only a representative JPEG per fragment. Vectors stay in memory."""
    observations=defaultdict(list)
    readings=defaultdict(list)
    best={}
    pending=[]
    def flush():
        if not pending:
            return
        for (key,n,_),vector in zip(pending,describe([crop for _,_,crop in pending])):
            observations[key].append((n,vector))
        pending.clear()
    images=frames(source,meta['width'],meta['height'],meta['fps'])
    try:
        for n,img in enumerate(images):
            if n%10==0:
                progress('Membandingkan penampilan dan nomor',int(90*n/meta['frame_count']))
            for key,box,score,clear in selected.get(n,[]):
                x,y,r,b=map(round,box)
                x,y,r,b=max(0,x),max(0,y),min(img.width,r),min(img.height,b)
                if r-x<4 or b-y<10:
                    continue
                crop=np.asarray(img.crop((x,y,r,b)))
                if score>best.get(key,-1):
                    best[key]=score
                    thumb=Image.fromarray(crop)
                    thumb.thumbnail((120,180))
                    thumb.save(output/f'{key}.jpg',quality=92)
                value=jersey(crop) if clear else None
                if value:
                    readings[key].append((n,value))
                pending.append((key,n,crop))
                if len(pending)==16:
                    flush()
    finally:
        images.close()
    flush()
    vectors={}
    for key,samples in observations.items():
        vectors[key]=gallery(samples)
        votes=readings[key]
        vectors[key]['votes']=votes
    numbers={}
    for key,votes in readings.items():
        winner=consensus([v for _,v in votes])
        times=[n for n,v in votes if v==winner]
        if times and max(times)-min(times)>=max(2,meta['fps']*.25):
            numbers[key]=winner
    return vectors,numbers


if __name__=='__main__':
    setup()

