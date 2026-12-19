import unittest

import cv2
import numpy as np

from pitch import estimate_step, fit, project, validate


class CalibrationTests(unittest.TestCase):
    def test_perspective_fit_and_inverse(self):
        known = np.array([[.55, .05, .15], [0, .57, .1], [.01, -.2, 1.]])
        points = np.array([[0.,0.],[1,0],[1,1],[0,1],[.5,.4],[.32,.72]])
        image = project(known, points)
        for n in (4,6):
            values, error = fit(np.column_stack((image,points))[:n].tolist(), (1280,720))
            inverse = np.linalg.inv(np.array(values).reshape(3,3))
            np.testing.assert_allclose(project(inverse, image), points, atol=1e-8)
            self.assertEqual(error,0)

    def test_invalid_input(self):
        for points in ([], [[0,0,0,0]]*4, [[i/4,i/4,i/4,i/4] for i in range(4)],
                       [[0,0,0,0],[1,0,1,0],[1,1,0,1],[0,1,1,1]]):
            with self.assertRaises(ValueError):
                fit(points,(1000,500))
        with self.assertRaises(ValueError):
            validate(dict(length=105,width=68,anchors=[dict(frame=20)]),dict(frames=20))

    def test_known_camera_pan_and_zoom(self):
        rng = np.random.default_rng(37)
        background = rng.integers(0,256,(360,640),np.uint8)
        mask = np.full_like(background,255)
        transform = np.array([[1.01,0.,6.],[0.,1.01,-4.]])
        moved = cv2.warpAffine(background,transform,(640,360))
        step = estimate_step(background,moved,mask)
        expected = np.array([[1.01,0.,6/640],[0.,1.01,-4/360],[0.,0.,1.]])
        np.testing.assert_allclose(step,expected,atol=.002)
        self.assertIsNone(estimate_step(background,np.zeros_like(background),mask))
        self.assertIsNone(estimate_step(background,moved,np.zeros_like(mask)))


if __name__ == '__main__':
    unittest.main()

