import unittest
import cv2
import numpy as np

import auto_pitch
import pitch
from refine import refine, timeline


class AutoPitchTests(unittest.TestCase):
    def test_midfield_and_missing_markings(self):
        image=np.full((540,960,3),[44,126,58],np.uint8)
        white=(230,230,230)
        self.assertIsNone(auto_pitch.detect(image))
        for y in (80,460):
            cv2.line(image,(0,y),(959,y),white,2)
        cv2.line(image,(480,80),(480,460),white,2)
        self.assertIsNone(auto_pitch.detect(image))
        cv2.ellipse(image,(480,270),(123,51),0,0,360,white,2)
        score,points=auto_pitch.detect(image)
        self.assertGreater(score,.78)
        m,_=pitch.fit(points,(960,540))
        actual=pitch.project(np.reshape(m,(3,3)),[[.5,.5],[.5+9.15/105,.5]])
        np.testing.assert_allclose(actual,[[.5,.5],[603/960,.5]],atol=.012)

    def test_camera_interpolation_and_scene_boundaries(self):
        identity=np.eye(3).flatten().tolist()
        cfg={'anchors':[dict(frame=0,cut=False,matrix=identity)]}
        at=timeline(cfg,[[0,0,1,0,0,0,1,0],[4,0,1,0,.4,0,1,0],[5,1,1,0,0,0,1,0]])
        np.testing.assert_allclose(at(2)[1]@[.5,.5,1],[.3,.5,1])
        self.assertIsNone(at(5)[1])
        self.assertNotEqual(at(4)[0],at(5)[0])


class FragmentTests(unittest.TestCase):
    def setUp(self):
        def segment(key,first,x):
            p=np.array([x,30])
            return dict(id=key,ids=[key],first=first,last=first+24,count=25,confidence=20.,
                        initial=0,final=0,start=p,end=p,inside=25,mapped=25)
        self.tracks={i:segment(i,t,x) for i,t,x in [(1,0,45),(2,28,46),(3,0,65),(4,0,72),(5,0,38)]}
        self.colors={i:np.array([105,235,130] if i<=3 else [220,220,220]) for i in self.tracks}

    def groups(self):
        players,_=refine(self.tracks,self.colors,25)
        return [v['sources'] for v in players.values()]

    def test_join_requires_compatible_time_position_and_team(self):
        self.assertIn([1,2],self.groups())
        for changes in [dict(first=20),dict(initial=1),dict(start=np.array([70,30])),dict(first=80)]:
            original=self.tracks[2].copy()
            self.tracks[2].update(changes)
            self.assertNotIn([1,2],self.groups())
            self.tracks[2]=original
        self.colors[2]=self.colors[4]
        self.assertNotIn([1,2],self.groups())

    def test_ambiguous_pair_stays_separate(self):
        self.tracks[3]['end']=np.array([47,30])
        self.assertEqual(len(self.groups()),5)

    def test_exclusions_and_provenance(self):
        for i in [6,7,8]:
            self.tracks[i]=dict(self.tracks[3],id=i,ids=[i])
            self.colors[i]=np.zeros(3)
        self.tracks[6]['inside']=2
        self.tracks[7]['count']=3
        players,filtered=refine(self.tracks,self.colors,25)
        self.assertEqual(filtered,{6:'outside',7:'short',8:'official'})
        self.assertEqual(sorted(i for p in players.values() for i in p['sources']),[1,2,3,4,5])
        self.assertTrue(all(0<=p['quality']<=100 for p in players.values()))

    def test_no_mapping_retains_unlocated_tracks(self):
        for t in self.tracks.values():
            t.update(mapped=0,inside=0,start=None,end=None)
        self.assertEqual(len(self.groups()),5)

