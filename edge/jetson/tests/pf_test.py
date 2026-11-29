import sys, time
sys.path.insert(0, "/workspace/src")
import cv2
from trt_detector import TrtDetector
from postfilter import PostFilter
det = TrtDetector("/workspace/models/best.engine", conf=0.10)
coco = TrtDetector("/workspace/models/coco_yolov8n.engine", conf=0.35, class_names={20: "elephant"})
pf = PostFilter({"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}, elephant_checker=coco)
for p in sys.argv[1:]:
    im = cv2.imread(p); t = time.perf_counter()
    raw = det.predict(im); out = pf.apply(im, list(raw))
    print(p.split("/")[-1], "%.0f ms" % ((time.perf_counter() - t) * 1000), "raw", [(d.species, round(d.confidence, 2)) for d in raw[:3]], "final", [(d.species, round(d.confidence, 2)) for d in out])
