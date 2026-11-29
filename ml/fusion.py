"""Grid-search post-processing rules on the tune half, report on the held-out half."""
import json, sys, itertools, hashlib
W = sys.argv[1]
TARGET = ("elephant", "tiger", "leopard")
VETO = {"person", "dog", "cat", "horse", "cow", "sheep", "bear", "zebra", "giraffe", "bird"}
base = json.load(open(f"{W}/preds/current.json")); aux = json.load(open(f"{W}/preds/aux.json"))
metas = {s: json.load(open(f"{s}/meta.json")) for s in base}
def iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    i = max(0, x2 - x1) * max(0, y2 - y1)
    return i / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - i + 1e-9)
def cover(a, b):  # fraction of a inside b
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return max(0, x2 - x1) * max(0, y2 - y1) / ((a[2]-a[0])*(a[3]-a[1]) + 1e-9)
half = lambda i: int(hashlib.md5(i.encode()).hexdigest(), 16) % 2

def apply(p, s, i):
    dets = []
    co = aux[s][i]["coco"]
    for d, z in zip(base[s][i], aux[s][i]["zoom"]):
        c = d["cls"]
        if c not in TARGET:
            continue
        sc = d["conf"]
        if p["zoom"]:
            sc = (sc + z.get(c, 0.0)) / 2
        if p["eleph"]:
            if any(o["cls"] == "elephant" and o["conf"] >= 0.35 and iou(o["box"], d["box"]) >= 0.3 for o in co):
                c = "elephant"; sc = max(sc, 0.9)
        if p["veto"] is not None and any(o["cls"] in VETO and o["conf"] >= p["veto"] and
                                           (iou(o["box"], d["box"]) >= 0.5 or cover(d["box"], o["box"]) >= 0.8) for o in co):
            continue
        bw, bh = d["box"][2] - d["box"][0], d["box"][3] - d["box"][1]
        if bw * bh < p["minarea"]:
            continue
        if sc >= p["thr"][c]:
            dets.append({"cls": c, "box": d["box"]})
    return dets

def score(p, which):
    out = {}
    for s in base:
        key = "phone" if s.endswith("phone") else "normal"
        tp = pos = fp = neg = 0; per = {k: [0, 0] for k in TARGET}; negfp = {}
        for i, m in metas[s].items():
            if which is not None and half(i) != which:
                continue
            dd = apply(p, s, i)
            if m["boxes"]:
                pos += 1
                hit = lambda sp, gl: any(x["cls"] == sp and any(iou(x["box"], g) >= 0.3 for g in gl) for x in dd)
                tp += any(hit(sp, gl) for sp, gl in m["boxes"].items())
                for sp, gl in m["boxes"].items():
                    per[sp][1] += 1; per[sp][0] += hit(sp, gl)
            else:
                neg += 1
                if dd:
                    fp += 1; n = m.get("neg", "?"); negfp[n] = negfp.get(n, 0) + 1
        out[key] = {"recall": tp / pos, "neg_fp": fp / neg, "per": {k: v[0] / max(1, v[1]) for k, v in per.items()}, "negfp": negfp, "n": [pos, neg]}
    return out

grid = []
ths = [0.3, 0.45, 0.6, 0.7, 0.8, 0.9]
for zoom, eleph, veto, minarea, te, tt, tl in itertools.product([False, True], [False, True], [None, 0.3, 0.5], [0, 0.002],
                                                               ths, ths, ths):
    grid.append({"zoom": zoom, "eleph": eleph, "veto": veto, "minarea": minarea, "thr": {"elephant": te, "tiger": tt, "leopard": tl}})
FP_MAX = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
best = {}
for p in grid:
    r = score(p, 0)
    fp = max(r["normal"]["neg_fp"], r["phone"]["neg_fp"])
    if fp > FP_MAX:
        continue
    obj = r["normal"]["recall"] + r["phone"]["recall"]
    key = (p["zoom"], p["eleph"], p["veto"] is not None)
    if key not in best or obj > best[key][0]:
        best[key] = (obj, p)
baseline = {"zoom": False, "eleph": False, "veto": None, "minarea": 0, "thr": {k: 0.75 for k in TARGET}}
report = {"baseline_0.75": {"params": baseline, "test": score(baseline, 1)}}
for key, (obj, p) in sorted(best.items()):
    name = "+".join(n for n, on in zip(("zoom", "elephant-check", "coco-veto"), key) if on) or "thresholds-only"
    report[name] = {"params": p, "tune_obj": obj, "test": score(p, 1)}
json.dump(report, open(f"{W}/preds/fusion_report.json", "w"), indent=1)
for k, v in report.items():
    t = v["test"]
    print(f"{k:38s} normal recall {t['normal']['recall']:.1%} FP {t['normal']['neg_fp']:.1%} | phone recall {t['phone']['recall']:.1%} FP {t['phone']['neg_fp']:.1%} | thr {v['params']['thr']} veto {v['params']['veto']} minarea {v['params']['minarea']}")
