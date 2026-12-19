"""ByteTrack-style two-pass IoU association with a constant-velocity XYAH Kalman filter."""
import lap
import numpy as np


def iou(a, b):
    left = np.maximum(a[:, None, :2], b[None, :, :2])
    right = np.minimum(a[:, None, 2:4], b[None, :, 2:4])
    overlap = np.maximum(0, right - left).prod(axis=2)
    area_a = (a[:, 2:4] - a[:, :2]).prod(axis=1)
    area_b = (b[:, 2:4] - b[:, :2]).prod(axis=1)
    return overlap / np.maximum(1e-6, area_a[:, None] + area_b - overlap)


def measurement(box):
    x, y, right, bottom = box[:4]
    h = max(1, bottom-y)
    return np.array([(right+x)/2, (bottom+y)/2, (right-x)/h, h])


class Track:
    motion = np.eye(8) + np.eye(8, k=4)

    def __init__(self, box, identifier, frame):
        self.id, self.last = identifier, frame
        self.mean = np.r_[measurement(box), np.zeros(4)]
        self.score = box[4]
        p, v = self.mean[3]/10, self.mean[3]/16
        self.cov = np.diag(np.square([p,p,.01,p,v,v,.00001,v]))
        self.confirmed = frame == 0

    def box(self):
        x,y,a,h = self.mean[:4]
        return [x-a*h/2, y-h/2, x+a*h/2, y+h/2]

    def predict(self, frame):
        if frame - self.last > 1:
            self.mean[7] = 0
        p, v = self.mean[3]/20, self.mean[3]/160
        self.mean = self.motion @ self.mean
        self.cov = self.motion @ self.cov @ self.motion.T + np.diag(np.square([p,p,.01,p,v,v,.00001,v]))

    def update(self, detection, frame):
        p = self.mean[3]/20
        innovation = self.cov[:4,:4] + np.diag(np.square([p,p,.1,p]))
        gain = np.linalg.solve(innovation, self.cov[:4]).T
        self.mean += gain @ (measurement(detection) - self.mean[:4])
        self.cov -= gain @ self.cov[:4]
        self.score, self.last, self.confirmed = detection[4], frame, True


def associate(tracks, boxes, frame, limit, fuse=False):
    if not len(boxes) or not tracks:
        return tracks, boxes
    scores = iou(np.array([t.box() for t in tracks]), boxes)
    if fuse:
        scores *= boxes[None,:,4]
    _, match, assigned = lap.lapjv(1 - scores, extend_cost=True, cost_limit=limit)
    unmatched = []
    for t, index in zip(tracks, match):
        if index < 0:
            unmatched.append(t)
        else:
            t.update(boxes[index], frame)
    return unmatched, boxes[assigned < 0]


class ByteTrack:
    def __init__(self, fps):
        self.tracks = []
        self.buffer = max(1,round(fps))
        self.next_id = 1

    def update(self, detections, frame):
        boxes = np.asarray(detections, dtype=float).reshape(-1,5)
        high, low = boxes[boxes[:,4]>=.28], boxes[boxes[:,4]<.28]
        established, tentative = [], []
        for track in self.tracks:
            track.predict(frame)
            (established if track.confirmed else tentative).append(track)
        missing, high = associate(established, high, frame, .82, True)
        # Only recently visible tracks may be recovered by low-confidence detections.
        associate([t for t in missing if t.last == frame-1], low, frame, .52)
        _, high = associate(tentative, high, frame, .75, True)
        self.tracks = [t for t in self.tracks if t.confirmed and frame-t.last <= self.buffer]
        for det in high:
            if det[4] >= .38:
                self.tracks.append(Track(det, self.next_id, frame))
                self.next_id += 1
        return [dict(id=t.id, bbox=[round(x,2) for x in t.box()], confidence=round(float(t.score),4))
                for t in self.tracks if t.confirmed and t.last == frame]
