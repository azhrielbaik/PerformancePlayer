import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import appearance
import identity as I


def player(key,start,team='A'):
    return dict(team=team,first=start,last=start+8,frames=9,quality=80,ocr=None)


def registry():
    frag={str(i):player(i,i*10) for i in range(1,14)}
    return dict(fragments=frag,players={k:I.single(k,f) for k,f in frag.items()},
                revision='test',history=[])


class PlayerTests(unittest.TestCase):
    def test_same_number_and_starters(self):
        reg=registry()
        for i in range(1,12):
            reg=I.edit(reg,dict(op='profile',id=i,team='A',name='',number=str(i),role='starter'))
        with self.assertRaises(ValueError):
            I.edit(reg,dict(op='profile',id=12,team='A',name='',number='12',role='starter'))
        with self.assertRaises(ValueError):
            I.edit(reg,dict(op='profile',id=12,team='A',name='',number='07',role='sub'))
        I.edit(reg,dict(op='profile',id=12,team='B',name='',number='7',role='starter'))
        I.edit(reg,dict(op='profile',id=12,team='A',name='',number='12',role='sub'))

    def test_merge_split_undo_preserves_sources(self):
        initial=registry()
        merged=I.edit(initial,dict(op='merge',id=1,other=2))
        self.assertEqual(merged['players']['1']['members'],['1','2'])
        self.assertIn('2',initial['players'])
        split=I.edit(merged,dict(op='split',id=1,member=2))
        self.assertEqual(initial['players'],split['players'])
        self.assertEqual(I.edit(split,dict(op='undo'))['players'],merged['players'])
        self.assertEqual(I.edit(merged,dict(op='undo'))['players'],initial['players'])

    def test_conflicting_matches(self):
        reg=registry()
        reg['fragments']['2']['first']=18
        with self.assertRaises(ValueError):
            I.edit(reg,dict(op='merge',id=1,other=2))
        for field,a,b in [('team','A','B'),('number','1','2'),('name','A','B'),('role','starter','sub')]:
            reg=registry()
            reg['players']['1'][field]=a
            reg['players']['2'][field]=b
            with self.assertRaises(ValueError):
                I.edit(reg,dict(op='merge',id=1,other=2))

    def test_predictor_and_ambiguous_match(self):
        frags={str(i):player(i,i*10) for i in [1,2]}
        pts=lambda n:[(j,np.array([j*.2,8])) for j in range(n,n+9)]
        ends={k:(pts(f['first']),pts(f['first']),0,0) for k,f in frags.items()}
        vectors={k:np.array([1,0]) for k in ('1','2','3')}
        np.testing.assert_allclose(I.motion(pts(10),25),[5,0],atol=1e-10)
        self.assertTrue(I.candidates(frags,ends,vectors,25)[0]['auto'])
        frags['3']=player(3,20)
        ends['3']=ends['2']
        self.assertFalse(any(c['auto'] for c in I.candidates(frags,ends,vectors,25)))
        frags['3']['team']='B'
        ends['2']=(pts(20),pts(20),1,1)
        self.assertEqual(I.candidates(frags,ends,vectors,25),[])
        distant=[(n,p+[40,0]) for n,p in pts(20)]
        ends['2']=(distant,distant,0,0)
        self.assertEqual(I.candidates(frags,ends,vectors,25),[])

    def test_clear_digits_and_abstention(self):
        crop=np.full((260,140,3),240,np.uint8)
        self.assertIsNone(appearance.jersey(crop))
        cv2.putText(crop,'42',(27,114),cv2.FONT_HERSHEY_SIMPLEX,2,(0,0,0),5)
        self.assertEqual(appearance.jersey(crop),'42')
        self.assertEqual(appearance.jersey(cv2.resize(crop,(35,65))),'42')
        self.assertIsNone(appearance.jersey(cv2.resize(crop,(22,42))))
        self.assertIsNone(appearance.consensus(['42','42','24']))
        self.assertEqual(appearance.consensus(['42','42','42','24']),'42')

    @unittest.skipUnless(appearance.installed(),'OSNet belum dipasang')
    def test_local_embedding(self):
        patch=np.full((120,60,3),148,np.uint8)
        features=appearance.describe([patch,patch])
        self.assertEqual(features.shape,(2,512))
        self.assertAlmostEqual(float(features[0]@features[1]),1,places=5)

    def test_export_uses_identity_without_filling_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'v5').mkdir()
            reg=I.edit(registry(),dict(op='merge',id=2,other=1))
            reg['players']['2']['number']='9'
            meta=dict(summary={},profiles={k:dict(sources=[int(k)],quality=80,frames=9) for k in reg['fragments']})
            data=[dict(frame=i,players=[dict(id=n)] if n else []) for i,n in enumerate([1,None,2])]
            original=json.dumps(meta)[:-1]+',"frames":[\n'+',\n'.join(map(json.dumps,data))+'\n]}'
            (root/'v5/tracking.json').write_text(original)
            I.publish(root,root,reg)
            export=I.read(root/'tracking.json')
            self.assertEqual(export['frames'][1]['players'],[])
            self.assertEqual(export['frames'][0]['players'][0]['fragmentId'],1)
            self.assertEqual(export['frames'][0]['players'][0]['id'],2)
            self.assertEqual(export['frames'][2]['players'][0]['number'],'9')
            self.assertEqual((root/'v5/tracking.json').read_text(),original)

