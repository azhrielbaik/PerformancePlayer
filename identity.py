"""Player registry. Rebuild the current result from cached fragments."""
from collections import defaultdict, deque
from copy import deepcopy
import json
import math
import uuid

import numpy as np

import appearance
import evidence
import lineup
import pitch
from refine import fragments_path, read, rows, timeline


def header(path):
    with path.open(encoding='utf-8') as f:
        return json.loads(next(f).strip()+']}')


def motion(points,fps):
    if len(points)<3:
        return np.zeros(2)
    t=np.array([n for n,p in points])/fps
    t-=t.mean()
    velocity=t@np.array([p for n,p in points])/(t@t)
    return velocity*min(1,10/max(1e-8,np.linalg.norm(velocity)))


def index_tracks(folder,meta):
    cfg=read(folder/'calibration.json') if (folder/'calibration.json').exists() else {'anchors':[]}
    camera=read(folder/'camera.json') if cfg.get('useCamera') and (folder/'camera.json').exists() else []
    at=timeline(cfg,camera)
    fragments={}
    ends={}
    samples=defaultdict(dict)
    crossings=evidence.Crossings(meta['fps'])
    window=max(3,round(meta['fps']*.44))
    for row in rows(fragments_path(folder)):
        n=row['frame']
        scene,inv=at(n)
        for obj in row['players']:
            key=str(obj['id'])
            profile=meta['profiles'][key]
            if key not in fragments:
                fragments[key]=dict(first=n,last=n,team=profile['team'],frames=profile['frames'],quality=profile['quality'],
                                    position=profile.get('position','field' if profile['team']!='?' else 'unknown'))
                ends[key]=[[],deque(maxlen=window),scene,scene]
            frag=fragments[key]
            head,tail,first_scene,last_scene=ends[key]
            x,y,r,b=obj['bbox']
            foot=[float((x+r)/2),b,max(1,b-y)]
            if 'lastFoot' in frag and scene==last_scene and 0<n-frag['last']<=max(1,meta['fps']*.15):
                prev=frag['lastFoot']
                jump=math.hypot(foot[0]-prev[0],b-prev[1])/max(foot[2],prev[2])
                if jump>.64+5*(n-frag['last'])/meta['fps']:
                    evidence.flag(frag,n,'jump')
            frag.setdefault('firstFoot',foot)
            frag['lastFoot']=foot
            if n!=frag['last']+1 or scene!=last_scene:
                tail.clear()
            frag['last']=n
            ends[key][3]=scene
            if inv is not None:
                u,v,z=inv@[(x+r)/(2*meta['width']),b/meta['height'],1]
                if abs(z)>1e-7 and -.02<=u/z<=1.02 and -.02<=v/z<=1.02:
                    point=np.array([cfg['length']*u/z,cfg['width']*v/z])
                    if len(head)<window and frag['first']+len(head)==n and scene==first_scene:
                        head.append((n,point))
                    tail.append((n,point))
                else:
                    tail.clear()
            # Temporal bins avoid sampling only one view of a player.
            seen=frag.get('seen',0)
            slot=int(12*seen/profile['frames'])
            frag['seen']=seen+1
            # Prefer an unobstructed torso to a high-confidence overlapping crop.
            overlap=0
            for other in row['players']:
                if other is obj:
                    continue
                l,t,u,v=other['bbox']
                area=max(0,min(r,u)-max(x,l))*max(0,min(b,v)-max(y,t))
                overlap=max(overlap,area/max(1,(r-x)*(b-y)))
            score=obj['confidence']*math.sqrt(max(1,b-y))*(1-.85*overlap)
            if score>samples[key].get(slot,(-1,))[0]:
                samples[key][slot]=(score,n,obj['bbox'],overlap<.22)
        crossings.observe(row,scene,fragments)
    selected=defaultdict(list)
    for key,choices in samples.items():
        fragments[key].pop('seen')
        for score,n,box,clear in choices.values():
            selected[n].append((key,box,score,clear))
    return fragments,ends,selected


def candidates(frags,ends,vectors,fps):
    # A prediction is evidence for linking only. It is never added to measured positions.
    result=[]
    recent=[]
    for b,right in sorted(frags.items(),key=lambda pair:pair[1]['first']):
        recent=[a for a in recent if right['first']-frags[a]['last']<=fps*10]
        head,_,scene,_=ends[b]
        for a in recent:
            left=frags[a]
            dt=(right['first']-left['last'])/fps
            if dt<=0 or a not in vectors or b not in vectors or ends[a][3]!=scene:
                continue
            if left['team']!=right['team'] or left['team']=='?':
                continue
            if left['ocr'] and right['ocr'] and left['ocr']!=right['ocr']:
                continue
            similarity=appearance.similarity(vectors[a],vectors[b])
            if similarity<.52:
                continue
            tail=ends[a][1]
            distance=error=None
            imageGap=None
            score=.74*similarity-.04*dt
            if tail and head and tail[-1][0]==left['last'] and head[0][0]==right['first']:
                move=head[0][1]-tail[-1][1]
                distance=float(np.linalg.norm(move))
                if distance>min(30,1.6+10*dt):
                    continue
                expected=(motion(tail,fps)+motion(head,fps))*.5*min(1.6,dt)
                error=float(np.linalg.norm(move-expected))
                if error>2.6+6*dt:
                    continue
                score=.58*similarity+.28*math.exp(-error/(1.7+3*dt))+.14*math.exp(-dt/3)
            elif dt<=.6 and 'lastFoot' in left and 'firstFoot' in right:
                x,y,h=left['lastFoot']
                u,v,s=right['firstFoot']
                if max(h,s)/min(h,s)<1.28:
                    imageGap=math.hypot(x-u,y-v)/max(h,s)
                    if imageGap<=.28+dt and similarity>=.91:
                        score=.65*similarity+.25*math.exp(-imageGap)+.1*math.exp(-dt)
            same_number=bool(left['ocr'] and left['ocr']==right['ocr'])
            if same_number:
                score+=.055
            if dt>3 and min(left['frames'],right['frames'])<fps*.5:
                score-=.065
            if dt>5:
                if distance is None or distance>min(12,dt*1.25) or error>7 or similarity<.89:
                    continue
                # Require distinctive evidence at re-entry. Teammates often look alike.
                if not same_number:
                    if similarity<.93:
                        continue
                    rivals=(k for k in recent if k in vectors and frags[k]['team']==right['team']
                            and frags[k]['last']>=right['first'])
                    if any(appearance.similarity(vectors[a],vectors[k])>=similarity-.01 for k in rivals):
                        continue
            if score>=.54:
                result.append(dict(a=a,b=b,score=round(min(1,score),4),similarity=round(similarity,4),
                                   imageGap=None if imageGap is None else round(imageGap,3),
                                   gap=round(dt,2),distance=None if distance is None else round(distance,2),
                                   error=None if error is None else round(error,2)))
        recent.append(b)
    result.sort(key=lambda c:-c['score'])
    lineup.select_links(result,frags)
    return result


def single(key,frag):
    return dict(members=[key],team=frag['team'],name='',number='',role='unknown')


def merge(players,frags,a,b):
    if a==b or a not in players or b not in players:
        raise ValueError('Pilih dua ID berbeda yang masih tersedia.')
    x,y=players[a],players[b]
    members=sorted(x['members']+y['members'],key=lambda k:frags[k]['first'])
    if any(frags[l]['last']>=frags[r]['first'] for l,r in zip(members,members[1:])):
        raise ValueError('Rentang waktu kedua ID tumpang tindih.')
    combined=dict(members=members)
    if 'position' in x or 'position' in y:
        positions={z.get('position','unknown') for z in (x,y)}-{'unknown'}
        if len(positions)>1 or 'referee' in positions:
            raise ValueError('Periksa kategori kedua lintasan sebelum menggabungkan.')
        combined['position']=next(iter(positions),'unknown')
    for field,empty in [('team','?'),('number',''),('name',''),('role','unknown')]:
        if x[field]!=empty and y[field]!=empty and x[field]!=y[field]:
            raise ValueError('Tim, nama, nomor atau status berbeda. Periksa profil lebih dahulu.')
        combined[field]=x[field] if x[field]!=empty else y[field]
    players[a]=combined
    del players[b]


def validate(players):
    numbers=set()
    starters=defaultdict(int)
    for p in players.values():
        if p['team'] not in ('A','B','?') or p['role'] not in ('starter','sub','unknown'):
            raise ValueError('Tim atau status pemain tidak valid.')
        if not isinstance(p['name'],str) or len(p['name'])>48 or any(ord(c)<32 for c in p['name']):
            raise ValueError('Nama maksimal 48 karakter.')
        number=p['number']
        if not isinstance(number,str) or number and not (number.isascii() and number.isdigit() and len(number)<=2):
            raise ValueError('Nomor punggung harus 0–99 atau kosong.')
        if p['team']=='?' and (number or p['role']!='unknown'):
            raise ValueError('Tentukan tim sebelum mengisi nomor atau status.')
        if number:
            pair=(p['team'],int(number))
            if pair in numbers:
                raise ValueError('Nomor sudah digunakan tim ini. Periksa apakah kedua ID perlu digabung.')
            numbers.add(pair)
        if p['role']=='starter':
            starters[p['team']]+=1
            if starters[p['team']]>11:
                raise ValueError('Maksimal 11 pemain awal per tim. Gunakan status pengganti.')


def edit(reg,action):
    reg=deepcopy(reg)
    players,frags=reg['players'],reg['fragments']
    op,key=action.get('op'),str(action.get('id',''))
    if op=='undo':
        if not reg['history']:
            raise ValueError('Belum ada perubahan untuk dibatalkan.')
        reg['players']=reg['history'].pop()
    else:
        if key not in players:
            raise ValueError('Pemain tidak ditemukan.')
        reg['history']=(reg['history']+[deepcopy(players)])[-15:]
        p=players[key]
        if op=='profile':
            for field in ['name','number','team','role']:
                value=action.get(field)
                if not isinstance(value,str):
                    raise ValueError('Profil tidak lengkap.')
                p[field]=value.strip()
            if reg.get('lineup'):
                if reg.get('advanced'):
                    position=action.get('position',p.get('position'))
                    if position not in ('unknown','field','goalkeeper','referee'):
                        raise ValueError('Kategori pemain tidak valid.')
                    if position=='referee' and (p['role']!='unknown' or p['team']!='?' or p['number']):
                        raise ValueError('Wasit tidak memakai tim, nomor pemain, atau ID lapangan.')
                    p['position']=position
                lineup.set_slot(players,key,action.get('slot',p['slot']))
        elif op=='merge':
            other=str(action.get('other',''))
            if reg.get('lineup') and not p['slot'] and players.get(other,{}).get('slot'):
                key,other=other,key
            keep=players[key].get('slot')
            merge(players,frags,key,other)
            if reg.get('lineup'):
                players[key]['slot']=keep
                if not keep:
                    lineup.set_slot(players,key,None)
        elif op=='split':
            member=str(action.get('member',''))
            if member not in p['members'] or (member==p['members'][0] if reg.get('lineup') else member==key):
                raise ValueError('Pilih potongan lain untuk dipisahkan.')
            p['members'].remove(member)
            if reg.get('lineup'):
                players['u'+member]=dict(single(member,frags[member]),slot=None)
                if reg.get('advanced'):
                    players['u'+member]['position']=frags[member]['position']
            else:
                players[member]=single(member,frags[member])
        else:
            raise ValueError('Tindakan tidak dikenal.')
    validate(reg['players'])
    if reg.get('lineup'):
        lineup.summarize(reg)
    reg['revision']=uuid.uuid4().hex
    return reg


def build(folder,job,output,progress):
    meta=header(fragments_path(folder))
    progress('Menghitung posisi dan arah',0)
    frags,ends,selected=index_tracks(folder,meta)
    vectors,numbers=appearance.extract(folder/('input'+job['ext']),meta,selected,output,progress)
    for k,f in frags.items():
        f['ocr']=numbers.get(k)
        f['photo']=k in vectors
        if k in vectors:
            evidence.inspect_views(f,vectors[k])
    links=candidates(frags,ends,vectors,meta['fps'])
    progress('Mencocokkan susunan pemain',98)
    reg=dict(revision=uuid.uuid4().hex,fps=meta['fps'],fragments=frags,
             links=links,history=[],model='OSNet x0.25',advanced=True)
    return lineup.assign(reg,rows(fragments_path(folder)),ends)


def publish(folder,output,reg):
    src=fragments_path(folder)
    meta=header(src)
    original=meta['profiles']
    profiles={}
    owner={}
    pending={}
    for key,p in reg['players'].items():
        if reg.get('lineup') and not p['slot']:
            pending.update({int(k):p for k in p['members']})
            continue
        parts=[original[k] for k in p['members']]
        total=sum(item['frames'] for item in parts)
        quality=sum(item['quality']*item['frames'] for item in parts)/total
        profiles[key]=dict(**p,frames=total,quality=round(quality),
                           sources=[n for item in parts for n in item['sources']])
        owner.update({int(n):int(key) for n in p['members']})
    meta.pop('frames')
    meta['summary']['players']=len(profiles)
    if reg.get('lineup'):
        meta['summary'].update(reg['stats'])
    if reg.get('advanced'):
        meta['reviewProfiles']={k:p for k,p in reg['players'].items() if not p['slot']}
        meta['excluded']={k:v for k,v in meta.get('excluded',{}).items() if v!='official'}
        for k,p in pending.items():
            if p['position']=='referee':
                meta['excluded'].update({str(i):'official' for i in original[str(k)]['sources']})
        meta['summary']['official']=reg['stats']['referees']
    meta.update(profiles=profiles,tracker='PitchTrack',revision=reg['revision'])
    path=output/'tracking.json'
    with path.with_suffix('.tmp').open('w',encoding='utf-8') as out:
        out.write(json.dumps(meta)[:-1]+',"frames":[\n')
        for row in rows(src):
            assigned=[]
            review=[]
            for obj in row['players']:
                v5=obj['id']
                if v5 in pending:
                    obj.update(fragmentId=obj.pop('id'),team=pending[v5]['team'],
                               position=pending[v5].get('position','unknown'))
                    review.append(obj)
                    continue
                key=owner[v5]
                p=profiles[str(key)]
                obj.update(id=p.get('slot',key),personId=key,fragmentId=v5,team=p['team'],number=p['number'])
                if reg.get('advanced'):
                    obj['position']=p['position']
                assigned.append(obj)
            row['players']=assigned
            if review:
                row['unassigned']=review
            out.write((',\n' if row['frame'] else '')+json.dumps(row,separators=(',',':')))
        out.write('\n]}')
    if reg.get('lineup'):
        lineup.save(output,reg)
    path.with_suffix('.tmp').replace(path)
    pitch.write_json(output/'registry.json',reg)


def render_video(folder,output,job,reg,progress):
    import tempfile
    from pathlib import Path
    from pipeline import render
    src=output/'tracking.json'
    meta=header(src)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        work=Path(tmp)
        with (work/'tracks.ndjson').open('w',encoding='utf-8') as dst:
            for row in rows(src):
                dst.write(json.dumps(row)+'\n')
        render(work,folder/('input'+job['ext']),meta['fps'],meta['frame_count'],meta['width'],meta['height'],
               lambda n:progress('Merender kotak dan jejak gerak',int(100*n/meta['frame_count'])))
        for name in ['tracking.mp4','cover.jpg']:
            (work/name).replace(output/name)
        pitch.write_json(output/'render.json',{'revision':reg['revision']})

