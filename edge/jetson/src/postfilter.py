"""Decision rules applied after the wildlife detector, chosen on a held-out eval set.

1. Elephant cross-check: the wildlife model sometimes calls an elephant "tiger"/"leopard" or
   gives it low confidence. A COCO yolov8n model has a reliable elephant class. When it sees an
   elephant overlapping a candidate box, the candidate becomes "elephant" with confidence >= 0.9.
   The COCO model only runs on frames that already have a candidate, so empty frames cost nothing.
2. Per-species thresholds instead of one global threshold.

Measured on the held-out half of the Open Images eval set (see wildguard-docs):
normal photos recall 51.8% -> 67.9%, false alarms 11.1% -> 9.8%;
phone-screen photos recall 10.7% -> 15.2%, false alarms 32.8% -> 20.9%; tiger recall unchanged.
"""

from __future__ import annotations

import logging
import time

log = logging.getLogger("wildguard.postfilter")

DEFAULT_THRESHOLDS = {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}


def _iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


class PostFilter:
    def __init__(self, thresholds: dict | None = None, elephant_checker=None, check_iou: float = 0.3,
                 boost_to: float = 0.9, check_every: int = 3, max_age_s: float = 0.5):
        self.thresholds = dict(DEFAULT_THRESHOLDS)
        self.thresholds.update({k.lower(): float(v) for k, v in (thresholds or {}).items()})
        self.checker = elephant_checker
        self.check_iou = check_iou
        self.boost_to = boost_to
        # The COCO check costs about as much as the main model. Running it on
        # every frame halved the FPS (14 -> 6.6), so it runs at most every
        # check_every-th frame that has candidates and its elephant boxes are
        # reused for up to max_age_s. The 4-of-5 frame confirmer smooths the rest.
        self.check_every = max(1, int(check_every))
        self.max_age_s = max_age_s
        self._frames_since = self.check_every
        self._cached: list = []
        self._cached_at = 0.0

    def apply(self, frame_bgr, dets: list) -> list:
        if not dets:
            return []
        if self.checker is not None:
            self._frames_since += 1
            now = time.monotonic()
            stale = now - self._cached_at > self.max_age_s
            if self._frames_since >= self.check_every or stale:
                try:
                    self._cached = [e.bbox_xyxy for e in self.checker.predict(frame_bgr)]
                except Exception as exc:  # never let the second opinion stop alerts
                    log.warning("Elephant check failed: %s", exc)
                    self._cached = []
                self._cached_at = now
                self._frames_since = 0
            elephants = self._cached
            for d in dets:
                if any(_iou(d.bbox_xyxy, e) >= self.check_iou for e in elephants):
                    d.species = "elephant"
                    d.confidence = max(d.confidence, self.boost_to)
        out = [d for d in dets if d.confidence >= self.thresholds.get(d.species, 1.01)]
        out.sort(key=lambda d: d.confidence, reverse=True)
        return out
