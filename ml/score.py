"""Return metrics as json for graphs. Usage: score.py preds.json out.json"""
import json, sys
TARGET = ("elephant", "tiger", "leopard")
def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - i + 1e-9)
preds = json.load(open(sys.argv[1])); res = {}
for s, P in preds.items():
    meta = json.load(open(f"{s}/meta.json")); key = "phone" if s.endswith("phone") else "normal"
    rows = []
    for t in [round(0.05 * k, 2) for k in range(2, 20)]:
        tp = pos = fp = neg = 0; per = {k: [0, 0] for k in TARGET}; negfp = {}
        for i, m in meta.items():
            d = [x for x in P.get(i, []) if x["conf"] >= t and x["cls"] in TARGET]
            if m["boxes"]:
                pos += 1
                tp += any(x["cls"] == sp and any(iou(x["box"], g) >= 0.3 for g in gl) for sp, gl in m["boxes"].items() for x in d)
                for sp, gl in m["boxes"].items():
                    per[sp][1] += 1
                    per[sp][0] += any(x["cls"] == sp and any(iou(x["box"], g) >= 0.3 for g in gl) for x in d)
            else:
                neg += 1
                if d:
                    fp += 1; n = m.get("neg", "?"); negfp[n] = negfp.get(n, 0) + 1
        rows.append({"thr": t, "recall": tp / pos, "neg_fp": fp / neg, "per": {k: v[0] / v[1] for k, v in per.items()}, "negfp": negfp})
    res[key] = rows
json.dump(res, open(sys.argv[2], "w"))
print("ok")
