"""Estimate broadcast pitch geometry from two touchlines and the centre circle."""
import cv2
import numpy as np

import pitch


def markings(image):
    b,g,r=cv2.split(image)
    grass=(g.astype(float)>np.maximum(b,r)*1.065)&(g>48)
    turf=cv2.blur(grass.astype(np.float32),(11,11))
    bright=cv2.morphologyEx(g,cv2.MORPH_TOPHAT,np.ones((9,9),np.uint8))
    mask=np.uint8((bright>16)&(g>105)&(turf>.27))*255
    return mask,turf


def lines(mask,turf):
    h,w=mask.shape
    edges=cv2.HoughLinesP(mask,1,np.pi/720,55,minLineLength=w*.13,maxLineGap=w*.038)
    if edges is None:
        return [],[],[]
    top,bottom,mid=[],[],[]
    for x,y,a,b in edges[:,0].astype(float):
        dx,dy=a-x,b-y
        size=np.hypot(dx,dy)
        if abs(dx)<abs(dy)*.57 and size>h*.22:
            slope=dx/dy
            mid.append((size,slope,x-slope*y))
        if abs(dy)>abs(dx)*.23 or size<w*.23:
            continue
        m=dy/dx
        offset=y-m*x
        far=offset+m*w/2<h*.5
        xs=np.arange(0,w,6)
        ys=np.rint(xs*m+offset).astype(int)
        valid=(ys>=12)&(ys<h-12)
        if valid.mean()<.48:
            continue
        xs,ys=xs[valid],ys[valid]
        # Prefer a continuous white stripe with turf towards the centre.
        inside=turf[ys+(10 if far else -10),xs].mean()
        if inside<.62:
            continue
        support=np.max([mask[ys+j,xs] for j in range(-2,3)],axis=0).mean()/255
        if support>.28:
            (top if far else bottom).append((support+size/w*.25,m,offset))
    def distinct(items):
        result=[]
        for score,m,b in sorted(items,reverse=True):
            if all(abs(m*k+b-s*k-c)>6 or abs(m-s)>.04 for s,c in result):
                result.append((m,b))
            if len(result)>=3:
                break
        return result
    k=w/2
    top,bottom=distinct(top),distinct(bottom)
    k=h/2
    return top,bottom,distinct(mid)


def match(mask,far,near,middle,length,width,dist):
    h,w=mask.shape
    def cross(line):
        m,b=line
        s,c=middle
        y=(b+m*c)/(1-m*s)
        return np.array([s*y+c,y,1.])
    t,b=cross(far),cross(near)
    if not (h*.38<b[1]-t[1]<h and 0<=t[1]<b[1]<h and 0<t[0]<w and 0<b[0]<w):
        return
    # The vanishing point along both touchlines fixes the transverse direction.
    k=(far[0]-near[0])/(b[1]-t[1]+near[0]*(t[0]-b[0]))
    q=np.array([1.,far[0],0])+t*k
    angle=np.arange(96)*2*np.pi/96
    dx=9.15*np.cos(angle)
    v=.5+9.15/width*np.sin(angle)
    def search(rs,scales):
        R,S=np.meshgrid(rs,scales)
        R,S=R.ravel()[:,None],S.ravel()[:,None]
        def component(i):
            return t[i]*(1-v)+b[i]*R*v+q[i]*S*dx
        z=component(2)
        xx=np.rint(component(0)/z).astype(int)
        yy=np.rint(component(1)/z).astype(int)
        err=dist[yy.clip(0,h-1),xx.clip(0,w-1)]
        err[(xx<0)|(xx>=w)|(yy<0)|(yy>=h)]=100
        scores=np.exp(-.16*err**2).mean(axis=1)
        i=int(scores.argmax())
        return scores[i],R[i,0],S[i,0],err[i]
    _,r,s,_=search(np.arange(.32,1.14,.03),np.arange(.004*w,.027*w,.0006*w))
    score,r,s,err=search(np.linspace(r-.04,r+.04,21),np.linspace(s-.8,s+.8,25))
    if score<.64 or min((a<3).mean() for a in np.split(err,4))<.32:
        return
    mat=np.column_stack((s*length*q,b*r-t,t-.5*s*length*q))
    mat[0]/=w
    mat[1]/=h
    corners=[(.5,0),(.5,1)]+[(.5+dx[j]/length,v[j]) for j in range(0,96,12)]
    points=np.column_stack((pitch.project(mat,np.array(corners)),corners))
    points=points[((points>=0)&(points<=1)).all(axis=1)].tolist()
    if len(points)<8:
        return
    try:
        pitch.fit(points,(w,h))
    except ValueError:
        return
    return float(score),points


def detect(image,length=105,width=68):
    mask,turf=markings(image)
    top,bottom,mid=lines(mask,turf)
    if not (top and bottom and mid):
        return
    dist=cv2.distanceTransform(255-mask,cv2.DIST_L2,3)
    best=None
    for t in top[:2]:
        for b in bottom[:2]:
            for m in mid[:2]:
                result=match(mask,t,b,m,length,width,dist)
                if result and (not best or result[0]>best[0]):
                    best=result
    return best
