"""For every eval image: COCO yolov8n detections + zoom re-check of each target candidate."""
import json, sys
import cv2
from ultralytics import YOLO
W = sys.argv[1]
det = YOLO(f"{W}/models/best_current.pt"); coco = YOLO(sys.argv[2])
base = json.load(open(f"{W}/preds/current.json"))
out = {}
for s, P in base.items():
    meta = json.load(open(f"{s}/meta.json")); r = {}
    ids = sorted(meta)
    for k in range(0, len(ids), 32):
        chunk = ids[k:k+32]
        imgs = [cv2.imread(f"{s}/images/{i}.jpg") for i in chunk]
        cres = coco.predict(imgs, conf=0.2, imgsz=640, verbose=False, device=0)
        for i, im, c in zip(chunk, imgs, cres):
            h, w = im.shape[:2]
            co = [{"cls": c.names[int(a)], "conf": float(b), "box": [x[0]/w, x[1]/h, x[2]/w, x[3]/h]}
                  for a, b, x in zip(c.boxes.cls.tolist(), c.boxes.conf.tolist(), c.boxes.xyxy.tolist())]
            zoom = []
            for dd in P.get(i, []):
                if dd["conf"] < 0.1:
                    zoom.append({}); continue
                x1, y1, x2, y2 = dd["box"]; bw, bh = x2 - x1, y2 - y1
                px, py = bw * 0.3 + 0.02, bh * 0.3 + 0.02
                X1, Y1 = int(max(0, x1 - px) * w), int(max(0, y1 - py) * h)
                X2, Y2 = int(min(1, x2 + px) * w), int(min(1, y2 + py) * h)
                crop = im[Y1:Y2, X1:X2]
                if crop.size == 0 or min(crop.shape[:2]) < 16:
                    zoom.append({}); continue
                zr = det.predict(crop, conf=0.05, imgsz=640, verbose=False, device=0)[0]
                best = {}
                for a, b in zip(zr.boxes.cls.tolist(), zr.boxes.conf.tolist()):
                    n = zr.names[int(a)].lower(); best[n] = max(best.get(n, 0), float(b))
                zoom.append(best)
            r[i] = {"coco": co, "zoom": zoom}
    out[s] = r
    print(s, len(r), flush=True)
json.dump(out, open(f"{W}/preds/aux.json", "w"))
