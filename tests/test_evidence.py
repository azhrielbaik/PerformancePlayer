import unittest
from unittest.mock import patch

import numpy as np

import appearance
import evidence
import identity
import lineup
import refine


class VisualEvidenceTests(unittest.TestCase):
    def test_gallery_rejects_occluded_view(self):
        a,b=np.eye(2)
        gallery=appearance.gallery([(i,v) for i,v in enumerate([a,a,b,a,a])])
        self.assertEqual(len(gallery['views']),4)
        self.assertAlmostEqual(appearance.similarity(gallery,gallery),1.)
        self.assertLess(appearance.similarity(gallery,appearance.gallery([(0,b)])),.1)

    def test_preprocessing_is_one_vote_per_frame(self):
        crop=np.zeros((100,50,3),np.uint8)
        crop[:,20:30]=255
        with patch.object(appearance,'read_digits',side_effect=['9','8','9']):
            self.assertIsNone(appearance.jersey(crop))
        with patch.object(appearance,'read_digits',side_effect=['9','9',None]):
            self.assertEqual(appearance.jersey(crop),'9')
        self.assertIsNone(appearance.consensus(['9','9']))

    def test_jersey_number_and_visual_changes(self):
        a,b=np.eye(2)
        views=appearance.gallery([(i,v) for i,v in enumerate([a,a,b,b])])
        views['votes']=[(0,'8'),(1,'8'),(2,'9'),(3,'9')]
        f={}
        evidence.inspect_views(f,views)
        self.assertEqual({s['reason'] for s in f['signals']},{'appearance','number'})

    def test_keeper_and_official_need_field_evidence(self):
        centres=[np.array([30,215,70]),np.array([210,210,210])]
        keeper=dict(count=30,mapped=28,inside=28,right=24,start=[97,32],end=[98,30])
        shirt=np.array([40,50,170])
        self.assertEqual(refine.classify(keeper,shirt,centres,25,105),('?','goalkeeper'))
        self.assertEqual(refine.classify(dict(keeper,right=3),shirt,centres,25,105),('?','unknown'))
        central=dict(keeper,right=0,central=26,start=[47,32],end=[54,30])
        self.assertEqual(refine.classify(central,shirt,centres,25,105),('?','referee'))
        self.assertEqual(refine.classify(dict(central,mapped=0),shirt,centres,25,105),('?','unknown'))
        self.assertEqual(refine.classify(central,centres[0],centres,25,105),('A','field'))

    def test_relative_motion_flags_swap_and_resets_at_cut(self):
        def check(reverse,cut=False):
            detector=evidence.Crossings(10)
            frags={'1':dict(team='A'),'2':dict(team='A')}
            for n in range(7):
                offset=(n-4)*20
                if reverse and n>4:
                    offset=-offset
                row=dict(frame=n,players=[dict(id=k,bbox=[x-10,0,x+10,100])
                           for k,x in [(1,150+offset+n),(2,150-offset+n)]])
                detector.observe(row,int(cut and n>=4),frags)
            return frags['1'].get('signals',[])
        self.assertFalse(check(False))
        self.assertEqual(check(True)[0]['peer'],'2')
        self.assertFalse(check(True,True))

    def test_long_gap_requires_same_scene_and_distinctive_match(self):
        a=dict(first=0,last=25,frames=26,team='A',ocr=None)
        b=dict(a,first=200,last=224)
        frags={'1':a,'2':b}
        ends={'1':([],[(25,np.array([10,12]))],0,0),
              '2':([(200,np.array([11,12]))],[],0,0)}
        vectors={k:np.array([1.,0.]) for k in ('1','2','3')}
        self.assertTrue(identity.candidates(frags,ends,vectors,25)[0]['auto'])
        self.assertFalse(identity.candidates(frags,dict(ends,**{'2':([],[],1,1)}),vectors,25))
        self.assertFalse(identity.candidates({'1':a,'2':dict(b,ocr='9',team='B')},ends,vectors,25))
        frags['3']=dict(a,last=210)
        ends['3']=([],[],0,0)
        self.assertFalse(identity.candidates(frags,ends,vectors,25))

    def test_short_occlusion_without_calibration(self):
        a=dict(first=0,last=25,frames=26,team='A',ocr=None,lastFoot=[20,50,80])
        b=dict(a,first=32,last=54,firstFoot=[25,51,80])
        ends={k:([],[],0,0) for k in ('1','2')}
        vectors={k:np.array([1.,0.]) for k in ends}
        match=identity.candidates({'1':a,'2':b},ends,vectors,25)[0]
        self.assertTrue(match['auto'])
        self.assertIsNone(match['distance'])
        b['firstFoot']=[140,45,80]
        self.assertFalse(identity.candidates({'1':a,'2':b},ends,vectors,25)[0]['auto'])

    def test_manual_referee_correction_updates_coverage_and_undo(self):
        f=dict(first=0,last=20,frames=21,quality=75,position='referee',team='?',ocr=None)
        reg=dict(fragments={'1':f},players={'u1':dict(identity.single('1',f),position='referee',slot=None)},
                 advanced=True,lineup=True,history=[],links=[],revision='old')
        lineup.summarize(reg)
        self.assertEqual(reg['stats']['totalDetections'],0)
        action=dict(op='profile',id='u1',position='goalkeeper',team='B',slot=12,role='starter',name='',number='')
        changed=identity.edit(reg,action)
        self.assertEqual(changed['stats']['totalDetections'],21)
        self.assertEqual(changed['stats']['goalkeepers'],1)
        self.assertIsInstance(changed['players']['12']['identityScore'],int)
        self.assertEqual(identity.edit(changed,dict(op='undo'))['stats'],reg['stats'])
        with self.assertRaises(ValueError):
            identity.edit(reg,dict(action,position='referee'))

