import sys
sys.argv = [sys.argv[0], sys.argv[1], "0.15"]
exec(open(sys.argv[1] + "/fusion.py").read().split("grid = []")[0])
orig = {s: {i: list(v) for i, v in P.items()} for s, P in base.items()}
origz = {s: {i: list(v["zoom"]) for i, v in P.items()} for s, P in aux.items()}
p = {"zoom": False, "eleph": True, "veto": None, "minarea": 0, "thr": {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}}
for floor in (0.1, 0.2, 0.25, 0.3, 0.4, 0.5):
    for s in base:
        for i in base[s]:
            keep = [k for k, d in enumerate(orig[s][i]) if d["conf"] >= floor]
            base[s][i] = [orig[s][i][k] for k in keep]; aux[s][i]["zoom"] = [origz[s][i][k] for k in keep]
    r = score(p, 1)
    print(f"floor {floor}: normal R {r['normal']['recall']:.1%} FP {r['normal']['neg_fp']:.1%} | phone R {r['phone']['recall']:.1%} FP {r['phone']['neg_fp']:.1%}")
