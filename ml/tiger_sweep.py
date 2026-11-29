import sys, json
sys.argv = [sys.argv[0], sys.argv[1], "0.15"]
src = open(sys.argv[1] + "/fusion.py").read().split("grid = []")[0]
exec(src)
for tt in (0.6, 0.65, 0.7, 0.75, 0.8, 0.9):
    for tl in (0.7, 0.8):
        p = {"zoom": False, "eleph": True, "veto": None, "minarea": 0, "thr": {"elephant": 0.9, "tiger": tt, "leopard": tl}}
        r = score(p, 1); a = score(p, None)
        print(f"tiger {tt} leopard {tl} | heldout normal R {r['normal']['recall']:.1%} FP {r['normal']['neg_fp']:.1%} phone R {r['phone']['recall']:.1%} FP {r['phone']['neg_fp']:.1%} | all-data tiger recall normal {a['normal']['per']['tiger']:.0%} phone {a['phone']['per']['tiger']:.0%} leopard {a['normal']['per']['leopard']:.0%}")
