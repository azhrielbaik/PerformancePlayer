"""Non-destructive local postprocessing of ByteTrack output."""
from collections import defaultdict
from bisect import bisect_right
import json
import subprocess as sp

import cv2
import numpy as np

import auto_pitch
import pitch
from pipeline import INPUT_OPTIONS


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def observations_path(folder):
    cache=folder/'observations.cache'
    return cache if cache.exists() else folder/'tracking.json'


def fragments_path(folder):
    cache=folder/'v5/fragments.cache'
    return cache if cache.exists() else folder/'v5/tracking.json'


def rows(path):
    with path.open(encoding='utf-8') as src:
        next(src)
        for line in src:
            if line.startswith(']}'):
                break
            yield json.loads(line.rstrip().rstrip(','))


def sample_video(source, meta, stride):
    w=960
    h=max(16,round(w*meta['height']/meta['width']))
    if h>1280:
        w,h=round(1280*meta['width']/meta['height']),1280
    cmd=['ffmpeg','-nostdin','-v','error',*INPUT_OPTIONS,'-i',str(source),'-map','0:v:0',
         '-vf',f"fps={meta['fps']},select=not(mod(n\\,{stride})),scale={w}:{h}",
         '-fps_mode','passthrough','-pix_fmt','bgr24','-f','rawvideo','-']
    pipe=sp.Popen(cmd,stdout=sp.PIPE)
    try:
        while data:=pipe.stdout.read(w*h*3):
            if len(data)!=w*h*3:
                raise ValueError('Frame sampel tidak lengkap.')
            yield np.frombuffer(data,np.uint8).reshape(h,w,3)
        if pipe.wait():
            raise ValueError('Video tidak dapat dibaca untuk analisis lapangan.')
    finally:
        pipe.stdout.close()
        if pipe.poll() is None:
            pipe.kill()
            pipe.wait()


def scan(source,tracking,meta,config,progress):
    # One shirt observation per ~0.2 s. Cap calibration attempts on long matches.
    stride=max(1,round(meta['fps']/5))
    period=max(1,round(meta['fps']/stride),int(np.ceil(meta['frame_count']/stride/1500)))
    shirts=defaultdict(list)
    anchors=[]
    samples=sample_video(source,meta,stride)
    try:
        for row in rows(tracking):
            i=row['frame']
            if i%stride:
                continue
            image=next(samples,None)
            if image is None:
                raise ValueError('Jumlah frame sampel berbeda dari hasil tracking.')
            h,w=image.shape[:2]
            if not config['anchors'] and not i%(period*stride) and w>=640:
                candidate=auto_pitch.detect(image,config['length'],config['width'])
                if candidate and candidate[0]>=.78:
                    anchors.append(dict(frame=i,points=candidate[1]))
            for obj in row['players']:
                samples_id=shirts[obj['id']]
                if len(samples_id)>=80:
                    continue
                x,y,r,b=obj['bbox']
                x,r=x*w/meta['width'],r*w/meta['width']
                y,b=y*h/meta['height'],b*h/meta['height']
                patch=image[max(0,round(.80*y+.20*b)):max(0,round(.52*y+.48*b)),
                            max(0,round(.73*x+.27*r)):max(0,round(.27*x+.73*r))]
                if patch.size>=9:
                    samples_id.append(np.median(patch.reshape(-1,3),axis=0))
            progress('Membaca jersey dan marka',int(32*(i+1)/meta['frame_count']))
    finally:
        samples.close()
    colors={}
    for key,values in shirts.items():
        color=np.median(values,axis=0)
        # Reduce the difference between a sunlit and shaded shirt of the same team.
        colors[key]=color*(.35+.65*220/max(160,color.max()))
    return anchors,colors


def timeline(config,camera):
    # Same camera compensation, interpolation, and scene boundaries as geometry.js.
    times=[s[0] for s in camera]
    cuts=[a['frame'] for a in config['anchors'] if a['cut']]
    def motion(n):
        i=bisect_right(times,n)-1
        cut=bisect_right(cuts,n)
        if i<0:
            return (0,cut),np.eye(3)
        frame,scene,*m=camera[i]
        m=np.array(m)
        if i+1<len(times) and camera[i+1][1]==scene:
            m=m+(np.array(camera[i+1][2:])-m)*(n-frame)/(times[i+1]-frame)
        return (scene,cut),np.array([*m,0,0,1]).reshape(3,3)
    groups=defaultdict(list)
    for a in config['anchors']:
        group,m=motion(a['frame'])
        groups[group].append((a['frame'],np.linalg.solve(m,np.reshape(a['matrix'],(3,3)))))
    def at(n):
        group,m=motion(n)
        choices=groups.get(group)
        if not choices:
            return group,None
        i=max(0,bisect_right(choices,n,key=lambda a:a[0])-1)
        f,v=choices[i]
        if n>f and i+1<len(choices):
            end,b=choices[i+1]
            v=v+(b-v)*(n-f)/(end-f)
        return group,np.linalg.inv(m@v)
    return at


def observations(tracking,meta,config,camera):
    at=timeline(config,camera if config['useCamera'] else [])
    tracks={}
    for row in rows(tracking):
        n=row['frame']
        group,inv=at(n)
        for obj in row['players']:
            key=obj['id']
            t=tracks.setdefault(key,dict(id=key,first=n,count=0,mapped=0,inside=0,confidence=0,
                                         start=None,initial=group,ids=[key]))
            x,_,r,b=obj['bbox']
            pos=None
            if inv is not None:
                u,v,z=inv@[(x+r)/(2*meta['width']),b/meta['height'],1]
                if abs(z)>1e-8:
                    pos=np.array([u/z*config['length'],v/z*config['width']])
                    t['mapped']+=1
                    t['inside']+=int(0<=pos[0]<=config['length'] and 0<=pos[1]<=config['width'])
                    # Require repeated observations in the goal area, not just an endpoint.
                    if 0<=pos[0]<=config['length'] and abs(pos[1]-config['width']/2)<=20.16:
                        for side,depth in [('left',pos[0]),('right',config['length']-pos[0])]:
                            if depth<=min(16.5,.2*config['length']):
                                t[side]=t.get(side,0)+1
                    if 17<pos[0]<config['length']-17:
                        t['central']=t.get('central',0)+1
            if n==t['first']:
                t['start']=pos
            t.update(last=n,end=pos,final=group)
            t['count']+=1
            t['confidence']+=obj['confidence']
    return tracks


def teams(tracks,shirts):
    # Weighted colour modes, avoiding forced two-team labels on one-colour footage.
    available=[t for t in tracks if t['id'] in shirts]
    if len(available)<4:
        return []
    colors=np.array([shirts[t['id']] for t in available])
    weights=np.array([t['count'] for t in available],float)
    centres=[]
    for _ in range(2):
        density=(np.linalg.norm(colors[:,None]-colors,axis=2)<52)@weights
        centre=colors[density.argmax()]
        near=np.linalg.norm(colors-centre,axis=1)<52
        if np.count_nonzero(near & (weights>0))<2 or density.max()<sum(t['count'] for t in available)*.12:
            return []
        centre=np.average(colors[near],axis=0,weights=weights[near])
        centres.append(centre)
        weights[np.linalg.norm(colors-centre,axis=1)<82]=0
    return centres


def classify(t,shirt,centres,fps,length):
    """Do not infer the keeper's team from the camera orientation."""
    if len(centres)!=2 or shirt is None:
        return '?','unknown'
    d=np.linalg.norm(np.asarray(centres)-shirt,axis=1)
    if min(d)<77 and abs(d[0]-d[1])>12:
        return 'AB'[int(d.argmin())],'field'
    if min(d)>95 and t['mapped']>=max(3,.6*t['count']) and t['inside']>.75*t['mapped']:
        if max(t.get('left',0),t.get('right',0))>=max(.7*t['mapped'],fps*.5):
            return '?','goalkeeper'
        if (t.get('central',t['mapped'])>=.75*t['mapped']
                and all(p is not None and 17<p[0]<length-17 for p in (t['start'],t['end']))):
            return '?','referee'
    return '?','unknown'


def refine(tracks,shirts,fps,length=105):
    pool=[]
    excluded={}
    for key,t in tracks.items():
        if t['mapped'] and t['inside']<.55*t['mapped']:
            excluded[key]='outside'
        elif t['count']<max(2,round(.24*fps)):
            excluded[key]='short'
        else:
            pool.append(t)
    centres=teams(pool,shirts)
    kept=[]
    for t in pool:
        key=t['id']
        t['team'],t['position']=classify(t,shirts.get(key),centres,fps,length)
        if t['position']=='referee':
            excluded[key]='official'
            continue
        kept.append(t)
    # Greedy, time-ordered fragment stitching. No simultaneous IDs or cross-cut links.
    groups=[]
    for t in sorted(kept,key=lambda a:(a['first'],a['id'])):
        options=[]
        for g in groups:
            dt=(t['first']-g['last'])/fps
            if not 0<dt<=1.8 or t['initial']!=g['final'] or t['team']=='?' or t['team']!=g['team']:
                continue
            if t['start'] is None or g['end'] is None:
                continue
            dist=np.linalg.norm(t['start']-g['end'])
            tint=np.linalg.norm(shirts[t['id']]-shirts[g['ids'][-1]])
            if dist<min(6,1+7*dt) and tint<58:
                options.append((dist+.025*tint+dt,g))
        options.sort(key=lambda a:a[0])
        if options and (len(options)==1 or options[1][0]-options[0][0]>1.3):
            g=options[0][1]
            g.update(last=t['last'],end=t['end'],final=t['final'])
            g['ids'].extend(t['ids'])
            for k in ['count','confidence','inside','mapped']:
                g[k]+=t[k]
        else:
            groups.append({**t,'ids':t['ids'].copy()})
    groups.sort(key=lambda g:(g['team']=='?',-g['count'],g['id']))
    players={}
    for number,g in enumerate(groups,1):
        n=g['count']
        score=.45*g['confidence']/n+.35*n/(g['last']-g['first']+1)+.2*min(1,n/(3*fps))
        players[number]=dict(sources=g['ids'],team=g['team'],quality=round(100*score),frames=n,
                             position=g['position'])
    return players,excluded


def run(folder,job,progress,output):
    source=folder/('input'+job['ext'])
    tracking=observations_path(folder)
    with tracking.open(encoding='utf-8') as f:
        meta=json.loads(next(f).strip()+']}')
    path=folder/'calibration.json'
    cfg=read(path) if path.exists() else dict(length=105,width=68,anchors=[],useCamera=False)
    cv2.setNumThreads(2)
    anchors,shirts=scan(source,tracking,meta,cfg,progress)
    camera_path=folder/'camera.json'
    camera=read(camera_path) if camera_path.exists() else []
    if anchors or cfg['useCamera']:
        if not camera:
            try:
                camera=pitch.estimate_camera(source,tracking,lambda p:progress('Mengikuti kamera',32+int(p*.22)))
            except ValueError:
                camera=[]
        if anchors:
            cfg=pitch.validate({**cfg,'anchors':anchors,'useCamera':bool(camera)},job)
            cfg['automatic']=True
        if not camera and cfg['useCamera']:
            raise ValueError('Koreksi kamera gagal. Periksa acuan manual.')
    progress('Menyaring dan menyambung ID',55)
    tracks=observations(tracking,meta,cfg,camera)
    players,excluded=refine(tracks,shirts,meta['fps'],cfg['length'])
    mapping={k:n for n,p in players.items() for k in p['sources']}
    report=dict(original=len(tracks),kept=len(players),joined=len(mapping)-len(players),
                outside=list(excluded.values()).count('outside'),short=list(excluded.values()).count('short'),
                official=list(excluded.values()).count('official'),anchors=len(cfg['anchors']),
                automatic=bool(cfg.get('automatic')),camera=bool(cfg['useCamera']))
    # Keep possible referees available for visual correction outside the player pool.
    for k,reason in excluded.items():
        if reason=='official':
            t=tracks[k]
            number=len(players)+1
            mapping[k]=number
            players[number]=dict(sources=[k],team='?',position='referee',frames=t['count'],
                                 quality=round(100*t['confidence']/t['count']))
    output.mkdir(parents=True,exist_ok=True)
    meta.pop('frames')
    meta.update(tracker='PitchTrack',profiles=players,excluded=excluded,summary=report)
    with (output/'fragments.cache').open('w',encoding='utf-8') as f:
        f.write(json.dumps(meta)[:-1]+',"frames":[\n')
        for row in rows(tracking):
            new=[]
            for o in row['players']:
                if o['id'] in mapping:
                    number=mapping[o['id']]
                    new.append({**o,'sourceId':o['id'],'id':number,'team':players[number]['team']})
            row['players']=new
            record=json.dumps(row,separators=(',',':'))
            f.write((',\n' if row['frame'] else '')+record)
        f.write('\n]}')
    return report,cfg,camera
