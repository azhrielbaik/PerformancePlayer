import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

import identity
import lineup


def clip(items,links=()):
    # Every synthetic fragment is visible for ten consecutive frames at 10 FPS.
    frags={str(i):dict(team=t,first=n,last=n+9,quality=q,frames=10,ocr=None)
           for i,(t,n,q) in enumerate(items,1)}
    reg=dict(revision='r',fps=10,fragments=frags,history=[],links=list(links))
    ends={k:([],[],0,0) for k in frags}
    rows=[dict(frame=n,players=[dict(id=int(k)) for k,f in frags.items() if f['first']<=n<=f['last']])
          for n in range(max((f['last'] for f in frags.values()),default=-1)+1)]
    return lineup.assign(reg,rows,ends),rows


def link(a,b,score):
    return dict(a=str(a),b=str(b),score=score,similarity=.9,error=.1,gap=.1)


def profile(reg,key,slot,role='starter',team='A'):
    return identity.edit(reg,dict(op='profile',id=key,slot=slot,role=role,team=team,name='',number=''))


class LineupTests(unittest.TestCase):
    def test_cap_teams_and_review(self):
        reg,_=clip([('A',0,80)]*14+[('B',0,80)]*16+[('?',0,95),('A',0,35)])
        self.assertEqual(reg['stats']['slots'],22)
        self.assertEqual(reg['stats']['review'],10)
        for n in range(1,23):
            self.assertEqual(reg['players'][str(n)]['team'],'A' if n<=11 else 'B')
        with self.assertRaises(ValueError):
            profile(reg,'u12',11)
        with self.assertRaises(ValueError):
            profile(reg,'u12',23)
        with self.assertRaises(ValueError):
            profile(reg,'1',12)
        reg,_=clip([('?',0,90),('A',0,30)])
        self.assertEqual(reg['stats']['slots'],0)
        self.assertEqual(profile(reg,'u1',1)['stats']['slots'],1)

    def test_link_ambiguity_and_split(self):
        items=[('A',0,80),('A',10,80),('A',10,80)]
        reg,_=clip(items,[link(1,2,.91),link(1,3,.9)])
        self.assertFalse(any(e['auto'] for e in reg['links']))
        self.assertEqual(reg['stats']['review'],1)
        reg,_=clip(items,[link(1,2,.91),link(1,3,.76)])
        self.assertEqual(reg['players']['1']['members'],['1','2'])
        split=identity.edit(reg,dict(op='split',id=1,member=2))
        self.assertIsNone(split['players']['u2']['slot'])
        self.assertEqual(identity.edit(split,dict(op='undo'))['players'],reg['players'])
        merged=identity.edit(split,dict(op='merge',id='u2',other=1))
        self.assertEqual(merged['players'],reg['players'])

    def test_review_merge_in_reverse_does_not_lose_fragment(self):
        reg,_=clip([('?',0,90),('?',10,90)])
        reg=identity.edit(reg,dict(op='merge',id='u2',other='u1'))
        reg=identity.edit(reg,dict(op='split',id='u1',member='2'))
        self.assertEqual(set(reg['players']),{'u1','u2'})

    def test_assignment_optimizes_across_competing_edges(self):
        edges=[link(1,3,.92),link(1,4,.89),link(2,3,.88)]
        self.assertEqual(set(lineup.matching(edges)),{('1','4'),('2','3')})

    def test_substitution_separate_stats_and_export(self):
        reg,rows=clip([('A',0,89),('A',10,80),('?',0,88)])
        self.assertEqual(reg['stats']['slots'],1)
        with self.assertRaises(ValueError):
            profile(reg,'u3',1,'sub')
        reg=profile(reg,'u2',1,'sub')
        self.assertEqual(reg['stats']['people'],2)
        self.assertEqual(reg['stats']['slots'],1)
        with self.assertRaises(ValueError):
            profile(reg,'1',None,'unknown')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'v5').mkdir()
            meta=dict(summary={},profiles={k:dict(sources=[int(k)],quality=80,frames=10) for k in reg['fragments']})
            src=json.dumps(meta)[:-1]+',"frames":[\n'+',\n'.join(map(json.dumps,rows))+'\n]}'
            (root/'v5/fragments.cache').write_text(src)
            identity.publish(root,root,reg)
            data=identity.read(root/'tracking.json')
            old,new=data['frames'][9],data['frames'][10]
            self.assertNotIn('id',old['unassigned'][0])
            self.assertEqual(set(data['profiles']),{'1','23'})
            self.assertEqual([row['players'][0]['id'] for row in (old,new)],[1,1])
            self.assertEqual([row['players'][0]['personId'] for row in (old,new)],[1,23])
            with closing(sqlite3.connect(root/'players.sqlite3')) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM players').fetchone()[0],2)
                self.assertEqual(db.execute('SELECT COUNT(person_id) FROM fragments').fetchone()[0],2)
                self.assertEqual(json.loads(db.execute('SELECT payload FROM registry').fetchone()[0]),reg)

