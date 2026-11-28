import sys, time, logging
logging.basicConfig(level=logging.INFO)
sys.path.insert(0, "/workspace/src")
import resource
import cv2
from trt_detector import TrtDetector
d = TrtDetector("/workspace/models/best.engine", conf=0.25)
for p in sys.argv[1:]:
    img = cv2.imread(p)
    t = time.perf_counter(); dets = d.predict(img); dt = (time.perf_counter() - t) * 1000
    print(p, img.shape, "%.1f ms" % dt, [(x.species, round(x.confidence, 3), [int(v) for v in x.bbox_xyxy]) for x in dets])
print("peak RSS MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
import sys as _s; print("torch loaded:", "torch" in _s.modules)
