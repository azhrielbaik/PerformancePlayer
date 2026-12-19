"""Local pitch calibration and optional background motion estimation."""
from pathlib import Path
import json
import math
import subprocess as sp
from itertools import pairwise

import numpy as np


def project(matrix, points):
    homogeneous = np.column_stack((points, np.ones(len(points)))) @ matrix.T
    if np.min(np.abs(homogeneous[:, 2])) < 1e-9:
        raise ValueError("Proyeksi tidak stabil. Sebarkan titik ke area yang lebih luas.")
    return homogeneous[:, :2] / homogeneous[:, 2:]


def fit(points, size):
    """Normalised DLT. Columns are image u,v and pitch s,t, all in [0,1]."""
    if not isinstance(points, list) or not 4 <= len(points) <= 32:
        raise ValueError("Tandai 4 sampai 32 pasangan titik.")
    p = np.asarray(points, dtype=float)
    if p.shape != (len(points),4) or not np.isfinite(p).all() or p.min()<0 or p.max()>1:
        raise ValueError("Titik harus berada di dalam gambar dan lapangan.")

    def normalise(values):
        centre = values.mean(axis=0)
        spread = np.linalg.norm(values-centre, axis=1).mean()
        if spread < .015 or np.linalg.svd(values-centre, compute_uv=False)[1] < .012:
            raise ValueError("Pilih titik yang tersebar dan tidak segaris.")
        if min(np.linalg.norm(values[i]-values[:i], axis=1).min() for i in range(1,len(p))) < .001:
            raise ValueError("Ada titik berulang. Pilih perpotongan garis yang berbeda.")
        gain = math.sqrt(2)/spread
        return (values-centre)*gain, np.array([[gain,0,-centre[0]*gain],[0,gain,-centre[1]*gain],[0,0,1]])

    dst, td = normalise(p[:,:2])
    src, ts = normalise(p[:,2:])
    rows = []
    for (x,y),(a,b) in zip(src,dst):
        rows.extend(([x,y,1,0,0,0,-a*x,-a*y,-a],[0,0,0,x,y,1,-b*x,-b*y,-b]))
    _,s,v = np.linalg.svd(rows,full_matrices=True)
    if s[7]/s[0] < 1e-5:
        raise ValueError("Susunan titik ambigu. Gunakan empat sudut atau lebih banyak acuan.")
    matrix = np.linalg.inv(td) @ v[-1].reshape(3,3) @ ts
    corners = np.array([[0,0,1],[1,0,1],[1,1,1],[0,1,1]])
    depth = corners @ matrix[2]
    if depth.min()*depth.max() <= 0 or np.linalg.cond(matrix) > 1e6:
        raise ValueError("Proyeksi terbalik atau tidak stabil. Periksa kembali urutan pasangan.")
    matrix /= depth.mean()
    errors = np.linalg.norm((project(matrix,p[:,2:])-p[:,:2])*size,axis=1)
    if errors.max() > .04 * max(size):
        raise ValueError("Posisi acuan tidak konsisten. Periksa kembali pasangan titik.")
    return matrix.flatten().tolist(), round(float(np.sqrt(np.mean(errors**2))),2)


def validate(config, job):
    length, width = float(config['length']),float(config['width'])
    if not (45<=length<=130 and 25<=width<=100 and length>width):
        raise ValueError("Panjang harus 45–130 m, lebar 25–100 m, dan panjang melebihi lebar.")
    anchors = config['anchors']
    if not isinstance(anchors,list) or len(anchors)>2000:
        raise ValueError("Daftar acuan tidak valid.")
    result = []
    for anchor in anchors:
        frame = anchor['frame']
        if type(frame) is not int or not 0<=frame<job['frames']:
            raise ValueError("Frame di luar video.")
        points = anchor['points']
        matrix,error = fit(points,(job['width'],job['height']))
        result.append(dict(frame=frame,points=points,matrix=matrix,error=error,cut=bool(anchor.get('cut'))))
    result.sort(key=lambda a:a['frame'])
    if any(a['frame']==b['frame'] for a,b in pairwise(result)):
        raise ValueError("Hanya satu acuan per frame.")
    return dict(length=length,width=width,anchors=result,useCamera=bool(config.get('useCamera')))


def write_json(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,allow_nan=False,separators=(',',':')),encoding='utf-8')
    tmp.replace(path)


def estimate_step(prev, gray, mask):
    """Track only background features. Reject unreliable matches and scene cuts."""
    import cv2
    h,w = gray.shape
    # Suppress pixel noise and resampling artefacts before the forward/backward check.
    prev = cv2.GaussianBlur(prev,(3,3),0)
    gray = cv2.GaussianBlur(gray,(3,3),0)
    points = cv2.goodFeaturesToTrack(prev,600,.003,8,mask=mask,blockSize=5)
    if points is None or len(points)<12:
        return None
    settings=dict(winSize=(23,23),maxLevel=3)
    moved,ok,err = cv2.calcOpticalFlowPyrLK(prev,gray,points,None,**settings)
    back,ok2,_ = cv2.calcOpticalFlowPyrLK(gray,prev,moved,None,**settings)
    good = (ok.ravel()>0)&(ok2.ravel()>0)&(err.ravel()<25)&(np.linalg.norm(back-points,axis=2).ravel()<1.6)
    src,dst = points[good,0], moved[good,0]
    if len(src)<10:
        return None
    # A local affine step is less prone to drift than fitting eight independent
    # perspective parameters to noisy flow between neighbouring images.
    m, inliers = cv2.estimateAffine2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=2.3)
    if m is None or inliers.sum()<max(9,.48*len(src),.12*len(points)):
        return None
    support = src[inliers.ravel()>0]
    if cv2.contourArea(cv2.convexHull(support)) < .035*w*h:
        return None
    singular = np.linalg.svd(m[:,:2],compute_uv=False)
    if np.linalg.det(m[:,:2])<=0 or singular.min()<.83 or singular.max()>1.18:
        return None
    scale = np.diag([w,h,1.])
    return np.linalg.inv(scale) @ np.vstack([m,[0,0,1]]) @ scale


def estimate_camera(source, tracking, progress):
    """FFmpeg decodes at the same constant time base used by the tracking pipeline."""
    import cv2
    from pipeline import INPUT_OPTIONS
    cv2.setNumThreads(2)
    with Path(tracking).open(encoding='utf-8') as rows:
        meta=json.loads(next(rows).strip()+']}')
        W,H=meta['width'],meta['height']
        factor=min(1,800/max(W,H))
        w,h=round(W*factor),round(H*factor)
        count=meta['frame_count']
        stride=max(1,round(meta['fps']/12))
        cmd=['ffmpeg','-loglevel','error','-nostdin',*INPUT_OPTIONS,'-i',str(source),'-map','0:v:0',
             '-vf',f"fps={meta['fps']},select=not(mod(n\\,{stride})),scale={w}:{h}",
             '-frames:v',str(math.ceil(count/stride)),'-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-']
        pipe=sp.Popen(cmd,stdout=sp.PIPE)
        segment=0
        matrix=np.eye(3)
        samples=[]
        try:
            for i in range(count):
                row=next(rows).rstrip().rstrip(',')
                if i%stride:
                    continue
                raw=pipe.stdout.read(w*h)
                if len(raw)!=w*h:
                    raise ValueError("Jumlah frame kamera tidak sesuai dengan hasil tracking.")
                gray=np.frombuffer(raw,np.uint8).reshape(h,w)
                if i:
                    step=estimate_step(prev,gray,mask)
                    if step is None:
                        segment+=1
                        matrix=np.eye(3)
                    else:
                        matrix=step @ matrix
                samples.append([i,segment,*matrix[:2].round(9).flatten().tolist()])
                mask=np.full((h,w),255,np.uint8)
                for item in json.loads(row)['players']:
                    x,y,r,b=item['bbox']
                    cv2.rectangle(mask,(int(x*w/W)-5,int(y*h/H)-5),(int(r*w/W)+5,int(b*h/H)+5),0,-1)
                prev=gray
                if len(samples)%5==0:
                    progress(int(100*(i+1)/count))
            if pipe.wait():
                raise ValueError("FFmpeg gagal membaca gambar kamera.")
        finally:
            pipe.stdout.close()
            if pipe.poll() is None:
                pipe.kill()
                pipe.wait()
    if len(samples)>1 and segment>=len(samples)-1:
        raise ValueError("Acuan visual kurang stabil. Gunakan beberapa frame acuan manual.")
    return samples

