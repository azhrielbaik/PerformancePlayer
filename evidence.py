"""Identity evidence is heuristic, never a probability of correctness."""
from collections import defaultdict, deque
from itertools import combinations

import numpy as np


def flag(frag,frame,reason,peer=None):
    flags=frag.setdefault('signals',[])
    if len(flags)<8 and not any(s['reason']==reason and s.get('peer')==peer for s in flags):
        flags.append(dict(frame=int(frame),reason=reason,peer=peer))


def inspect_views(frag,views):
    frag['samples']=len(views['frames'])
    frag['consistency']=round(100*views['consistency'])
    frag['numberVotes']=sum(v==frag.get('ocr') for _,v in views['votes'])
    matrix=views['allViews']
    # Require persistence on both sides of the change to ignore a single bad crop.
    for i in range(2,len(matrix)-1):
        a,b=matrix[i-2:i],matrix[i:i+2]
        if a[0]@a[1]>.84 and b[0]@b[1]>.84 and np.mean(a@b.T)<.74:
            flag(frag,views['frames'][i],'appearance')
    votes=views['votes']
    for i in range(2,len(votes)-1):
        if votes[i-2][1]==votes[i-1][1]!=votes[i][1]==votes[i+1][1]:
            flag(frag,votes[i][0],'number')


class Crossings:
    """Compare relative trajectories around close encounters, cancelling camera translation."""
    def __init__(self,fps):
        self.hop=max(2,round(fps*.20))
        self.history=deque(maxlen=3*self.hop+1)
        self.scene=None

    def observe(self,row,scene,frags):
        if scene!=self.scene:
            self.history.clear()
            self.scene=scene
        points={}
        for obj in row['players']:
            key=str(obj['id'])
            if frags[key]['team']=='?':
                continue
            l,t,r,b=obj['bbox']
            points[key]=((l+r)*.5,b,max(1,b-t))
        self.history.append(points)
        h=self.hop
        if len(self.history)<3*h+1 or row['frame']%max(1,h//2):
            return
        for a,b in combinations(points,2):
            if frags[a]['team']!=frags[b]['team']:
                continue
            pair=[]
            for index in (0,h,2*h,3*h):
                past=self.history[index]
                if a not in past or b not in past:
                    break
                x,y,r=past[a]
                u,v,s=past[b]
                pair.append(complex(x-u,y-v)/(.5*(r+s)))
            if len(pair)!=4:
                continue
            start,before,near,after=pair
            if min(abs(before),abs(near))>.56 or not .35<abs(after)<2.3:
                continue
            expected=before+2*(before-start)
            if abs(after+expected)<.45*abs(after-expected) and abs(after-expected)>.95:
                for x,y in ((a,b),(b,a)):
                    flag(frags[x],row['frame']-h,'crossing',y)


def assess(reg):
    """Recompute after every correction so confidence and alerts follow current groups."""
    frags,players=reg['fragments'],reg['players']
    by_pair={(e['a'],e['b']):e for e in reg['links']}
    owner={k:key for key,p in players.items() for k in p['members']}
    stats=reg['stats']
    stats.update(flagged=0,recovered=0,goalkeepers=0,referees=0,numberHints=0)
    for key,p in players.items():
        members=p['members']
        position=p.get('position','unknown')
        if position=='referee':
            stats['referees']+=1
        elif position=='goalkeeper':
            stats['goalkeepers']+=1
        signals=[]
        total=sum(frags[k]['frames'] for k in members)
        quality=stability=support=0
        for k in members:
            f=frags[k]
            weight=f['frames']/total
            quality+=weight*f['quality']
            stability+=weight*f.get('consistency',0)
            support+=weight*min(1,f.get('samples',0)/6)
            for item in f.get('signals',[]):
                other=players.get(owner.get(item.get('peer')))
                if other and (other is p or other['team']!=p['team'] or other.get('position')=='referee'):
                    continue
                signals.append(dict(item,member=k,peerSlot=other.get('slot') if other else None))
        links=[]
        for a,b in zip(members,members[1:]):
            link=by_pair.get((a,b))
            if link and link['auto'] and p['slot']:
                stats['recovered']+=1
            links.append(link['score'] if link else .45)
            if not link or link['score']<.76 or link.get('gap',0)>5:
                signals.append(dict(member=b,frame=frags[b]['first'],reason='gap'))
        numbers={frags[k]['ocr'] for k in members if frags[k].get('ocr')}
        p['suggestedNumber']=next(iter(numbers)) if len(numbers)==1 else None
        if p['suggestedNumber'] and position!='referee':
            stats['numberHints']+=1
        if len(numbers)>1 or (p['number'] and numbers and p['number'] not in numbers):
            k=next(k for k in members if frags[k].get('ocr') and frags[k]['ocr']!=(p['number'] or frags[members[0]].get('ocr')))
            signals.append(dict(member=k,frame=frags[k]['first'],reason='number'))
        p['alerts']=sorted(signals,key=lambda s:s['frame']) if position!='referee' else []
        if p['alerts'] and p['slot']:
            stats['flagged']+=1
        score=.5*quality+.30*stability+10*support+10*min(links,default=1)
        score-=min(30,12*len(signals))
        if p['team']=='?':
            score-=15
        p['identityScore']=max(0,min(99,round(score))) if p['slot'] else None
        p['weakestLink']=round(100*min(links)) if links else None

