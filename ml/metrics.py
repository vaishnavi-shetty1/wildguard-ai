"""Score saved predictions. Usage: metrics.py preds.json [thr ...]"""
import json, sys
TARGET = ("elephant", "tiger", "leopard")
def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - i + 1e-9)
preds = json.load(open(sys.argv[1]))
thrs = [float(t) for t in sys.argv[2:]] or [0.25, 0.4, 0.5, 0.6, 0.75]
for s, P in preds.items():
    meta = json.load(open(f"{s}/meta.json"))
    print("==", s.split("/data/")[-1])
    for t in thrs:
        tp = pos = fp = neg = wrong = 0
        per = {k: [0, 0] for k in TARGET}
        negfp = {}
        for i, m in meta.items():
            d = [x for x in P.get(i, []) if x["conf"] >= t and x["cls"] in TARGET]
            if m["boxes"]:
                pos += 1
                ok = any(x["cls"] == sp and any(iou(x["box"], g) >= 0.3 for g in gl) for sp, gl in m["boxes"].items() for x in d)
                tp += ok
                for sp in m["boxes"]:
                    per[sp][1] += 1
                    per[sp][0] += any(x["cls"] == sp and any(iou(x["box"], g) >= 0.3 for g in m["boxes"][sp]) for x in d)
                wrong += any(x["cls"] not in m["boxes"] for x in d)
            else:
                neg += 1
                if d:
                    fp += 1
                    negfp[m.get("neg", "?")] = negfp.get(m.get("neg", "?"), 0) + 1
        print(f" thr {t:.2f}  recall {tp/pos:6.1%} ({tp}/{pos})  per-species " +
              " ".join(f"{k} {v[0]}/{v[1]}" for k, v in per.items()) +
              f"  wrong-species-imgs {wrong}  neg-FP {fp/neg:6.1%} ({fp}/{neg})  " +
              ", ".join(f"{k}:{v}" for k, v in sorted(negfp.items(), key=lambda x: -x[1])))
