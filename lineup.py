"""Local, per-video lineup. Track fragments are never recycled as player IDs."""
from collections import defaultdict
from contextlib import closing
import json
import sqlite3

import lap
import numpy as np
import evidence


def matching(edges):
    """Maximum weight one-to-one links, with a free unmatched option per row.

    Solve independent components separately so the matrix size depends on local
    ambiguity, not on the length of the entire match.
    """
    graph=defaultdict(set)
    scores={}
    for e in edges:
        left,right=('out',e['a']),('in',e['b'])
        graph[left].add(right)
        graph[right].add(left)
        scores[left,right]=e['score']
    while graph:
        todo=[next(iter(graph))]
        component=set()
        while todo:
            node=todo.pop()
            if node not in component:
                component.add(node)
                todo.extend(graph.pop(node))
        left=sorted(n for n in component if n[0]=='out')
        right=sorted(n for n in component if n[0]=='in')
        cost=np.zeros((len(left),len(right)+len(left)))
        for i,a in enumerate(left):
            for j,b in enumerate(right):
                cost[i,j]=.72-scores.get((a,b),0)
        _,columns,_=lap.lapjv(cost,extend_cost=True)
        for i,j in enumerate(columns):
            if 0<=j<len(right) and cost[i,j]<0:
                yield left[i][1],right[j][1]


def select_links(links,frags):
    options=[]
    alternatives=defaultdict(list)
    for e in links:
        e['auto']=False
        a,b=frags[e['a']],frags[e['b']]
        if (a['last']>=b['first'] or a['team'] not in ('A','B') or a['team']!=b['team']
                or e['score']<.73 or e['similarity']<.73 or e['gap']>10
                or (a.get('ocr') and b.get('ocr') and a['ocr']!=b['ocr'])):
            continue
        if e['error'] is None:
            if e.get('imageGap') is None or e['gap']>.6 or e['score']<.84 or e['similarity']<.91:
                continue
        elif e['error']>1.4+2.1*e['gap']:
            continue
        if e['gap']>5 and (e['score']<.77 or e['similarity']<.89 or e['error']>7):
            continue
        options.append(e)
        for side in ('a','b'):
            alternatives[side,e[side]].append(e['score'])
    chosen=set(matching(options))
    for e in options:
        if (e['a'],e['b']) not in chosen:
            continue
        # Even an optimal assignment can be ambiguous for identical shirts.
        if any(sum(s>=e['score']-.035 for s in alternatives[side,e[side]])>1 for side in ('a','b')):
            continue
        e['auto']=True


def groups(reg):
    frags=reg['fragments']
    if not reg.get('advanced'):
        select_links(reg['links'],frags)
    following={e['a']:e for e in reg['links'] if e['auto']}
    seen=set()
    for k in sorted(frags,key=lambda k:(frags[k]['first'],int(k))):
        if k in seen:
            continue
        chain=[k]
        number=frags[k].get('ocr')
        while k in following:
            edge=following[k]
            k=edge['b']
            hint=frags[k].get('ocr')
            if number and hint and hint!=number:
                edge['auto']=False
                break
            number=number or hint
            edge['auto']=True
            chain.append(k)
            seen.add(k)
        yield chain


def assign(reg,observations,ends):
    """Seed IDs only where different people have evidence of being distinct."""
    frags,fps=reg['fragments'],reg['fps']
    chains=list(groups(reg))
    owner={k:i for i,g in enumerate(chains) for k in g}
    distinct=defaultdict(set)
    seeds={'A':set(),'B':set()}
    weights={}
    for i,g in enumerate(chains):
        frames=sum(frags[k]['frames'] for k in g)
        quality=sum(frags[k]['frames']*frags[k]['quality'] for k in g)/frames
        if frames>=max(3,round(.5*fps)) and quality>=55:
            weights[i]=frames*quality
    for row in observations:
        teams=defaultdict(set)
        for obj in row['players']:
            k=str(obj['id'])
            i=owner[k]
            if i in weights:
                teams[frags[k]['team']].add(i)
        for team in seeds:
            visible=teams[team]
            for i in visible:
                distinct[i].update(visible-{i})
            top=tuple(sorted(visible,key=lambda i:(-weights[i],i))[:11])
            if top:
                seeds[team].add(top)

    def separate(i,j):
        if j in distinct[i]:
            return True
        # Two distant positions within a short interval may rule out a shared
        # identity even if the two players were never visible at the same time.
        for a,b in ((i,j),(j,i)):
            for x in chains[a]:
                for y in chains[b]:
                    dt=(frags[y]['first']-frags[x]['last'])/fps
                    if not 0<dt<=2 or ends[x][3]!=ends[y][2]:
                        continue
                    tail,head=ends[x][1],ends[y][0]
                    if tail and head and tail[-1][0]==frags[x]['last'] and head[0][0]==frags[y]['first']:
                        if np.linalg.norm(tail[-1][1]-head[0][1])>3+12*dt:
                            return True
        return False

    slots={}
    for team,offset in [('A',1),('B',12)]:
        score=lambda group:(len(group),sum(weights[i] for i in group),tuple(-i for i in group))
        anchor=list(max(seeds[team],key=score,default=()))
        if len(anchor)<11:
            for i in sorted(weights,key=lambda i:(-weights[i],i)):
                if i not in anchor and frags[chains[i][0]]['team']==team and all(separate(i,j) for j in anchor):
                    anchor.append(i)
                    if len(anchor)==11:
                        break
        for slot,i in enumerate(anchor,offset):
            slots[i]=slot
    players={}
    for i,g in enumerate(chains):
        slot=slots.get(i)
        key=str(slot) if slot else 'u'+g[0]
        players[key]=dict(members=g,team=frags[g[0]]['team'],name='',number='',slot=slot,
                          role='starter' if slot else 'unknown')
        if reg.get('advanced'):
            players[key]['position']=frags[g[0]]['position']
    reg.update(lineup=True,players=players)
    summarize(reg)
    return reg


def summarize(reg):
    players=reg['players']
    frags=reg['fragments']
    assigned=[p for p in players.values() if p['slot'] is not None]
    slots=defaultdict(list)
    for p in assigned:
        slot=p['slot']
        if type(slot)!=int or not 1<=slot<=22 or p['team']!=('A' if slot<=11 else 'B'):
            raise ValueError('Pilih ID 1–11 untuk Tim A atau 12–22 untuk Tim B.')
        slots[slot].append((min(frags[k]['first'] for k in p['members']),
                            max(frags[k]['last'] for k in p['members']),p['role']))
    for group in slots.values():
        group.sort()
        if group[0][2]!='starter' or any(b[2]!='sub' or b[0]<=a[1] for a,b in zip(group,group[1:])):
            raise ValueError('Pilih ID pemain awal yang sudah selesai bermain sebelum pengganti masuk.')
    count=sum(frags[k]['frames'] for p in assigned for k in p['members'])
    total=sum(frags[k]['frames'] for p in players.values() if p.get('position')!='referee' for k in p['members'])
    reg['stats']=dict(slots=len(slots),people=len(assigned),review=len(players)-len(assigned),
                      assignedDetections=count,totalDetections=total)
    if reg.get('advanced'):
        evidence.assess(reg)


def set_slot(players,key,slot):
    p=players.pop(key)
    if p['role']=='unknown':
        slot=None
        new='u'+p['members'][0]
    elif type(slot)!=int or not 1<=slot<=22:
        raise ValueError('Pilih ID lapangan terlebih dahulu.')
    elif p['role']=='starter':
        new=str(slot)
    else:
        new=key if key.isdigit() and int(key)>22 else str(max([22]+[int(k) for k in players if k.isdigit()])+1)
    if new in players:
        raise ValueError('ID sudah terisi. Gabungkan potongan atau pindahkan pemilik ID ke daftar tinjauan.')
    p['slot']=slot
    players[new]=p


def save(output,reg):
    """Transactional SQLite projection for local queries, keyed by registry revision."""
    with closing(sqlite3.connect(output/'players.sqlite3')) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS players (person_id INTEGER PRIMARY KEY, slot INTEGER, team TEXT, name TEXT, number TEXT, role TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS fragments (fragment_id INTEGER PRIMARY KEY, person_id INTEGER, first_frame INTEGER, last_frame INTEGER)')
        db.execute('CREATE TABLE IF NOT EXISTS registry (revision TEXT PRIMARY KEY, payload TEXT)')
        for table in ('fragments','players','registry'):
            db.execute('DELETE FROM '+table)
        db.execute('INSERT INTO registry VALUES (?,?)',(reg['revision'],json.dumps(reg)))
        for key,p in reg['players'].items():
            person=int(key) if p['slot'] else None
            if person:
                db.execute('INSERT INTO players VALUES (?,?,?,?,?,?)',
                           (person,p['slot'],p['team'],p['name'],p['number'],p['role']))
            db.executemany('INSERT INTO fragments VALUES (?,?,?,?)',
                           ((int(k),person,reg['fragments'][k]['first'],reg['fragments'][k]['last']) for k in p['members']))

