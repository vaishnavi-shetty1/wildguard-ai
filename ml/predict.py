"""Run a model over eval sets, save raw detections (conf>=0.1) as json."""
import json, sys, os
from ultralytics import YOLO
model_path, out = sys.argv[1], sys.argv[2]; sets = sys.argv[3:]
m = YOLO(model_path, task="detect")
res = {}
for s in sets:
    meta = json.load(open(f"{s}/meta.json"))
    ids = sorted(meta)
    paths = [f"{s}/images/{i}.jpg" for i in ids]
    r = {}
    for k in range(0, len(paths), 32):
        for i, p in zip(ids[k:k+32], m.predict(paths[k:k+32], conf=0.1, iou=0.45, imgsz=640, verbose=False, device=0 if not model_path.endswith(".onnx") else "cpu")):
            h, w = p.orig_shape
            r[i] = [{"cls": p.names[int(c)].lower(), "conf": float(cf), "box": [b[0]/w, b[1]/h, b[2]/w, b[3]/h]}
                    for c, cf, b in zip(p.boxes.cls.tolist(), p.boxes.conf.tolist(), p.boxes.xyxy.tolist())]
    res[s] = r
json.dump(res, open(out, "w"))
print("saved", out, {k: len(v) for k, v in res.items()})
