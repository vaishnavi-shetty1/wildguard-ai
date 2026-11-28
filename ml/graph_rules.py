import sys, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
W, OUT = sys.argv[1], sys.argv[2]
sys.argv = [sys.argv[0], W, "0.15"]
exec(open(W + "/fusion.py").read().split("grid = []")[0])
T = ("elephant", "tiger", "leopard")
cfgs = {
  "Today (one threshold 0.75)": {"zoom": False, "eleph": False, "veto": None, "minarea": 0, "thr": {k: 0.75 for k in T}},
  "Per-species thresholds only": {"zoom": False, "eleph": False, "veto": None, "minarea": 0, "thr": {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}},
  "+ COCO veto (rejected)": {"zoom": False, "eleph": True, "veto": 0.5, "minarea": 0, "thr": {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}},
  "+ zoom re-check (rejected)": {"zoom": True, "eleph": True, "veto": None, "minarea": 0, "thr": {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}},
  "CHOSEN: + elephant cross-check": {"zoom": False, "eleph": True, "veto": None, "minarea": 0, "thr": {"elephant": 0.9, "tiger": 0.75, "leopard": 0.8}},
}
res = {k: score(v, 1) for k, v in cfgs.items()}
json.dump(res, open(f"{OUT}/../rules_heldout_results.json", "w"), indent=1)
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3})
fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
cols = ["#7f8c8d", "#e9c46a", "#bc6c25", "#8d99ae", "#2a9d8f"]
for ax, cond, title in zip(axs, ("normal", "phone"), ("Normal photos", "Photos shown on a phone screen")):
    for (k, r), c in zip(res.items(), cols):
        ax.scatter(r[cond]["neg_fp"] * 100, r[cond]["recall"] * 100, s=160 if "CHOSEN" in k else 80, color=c, label=k, edgecolor="k", zorder=3)
    ax.set_xlabel("False alarms on images with no target (%)  -  lower is better"); ax.set_title(title)
    ax.set_xlim(0, max(40, ax.get_xlim()[1])); ax.set_ylim(0, 100)
axs[0].set_ylabel("Target animals found (%)  -  higher is better")
axs[1].legend(fontsize=8, loc="upper right")
fig.suptitle("Post-processing rules, held-out half of eval set (model unchanged)")
fig.tight_layout(); fig.savefig(f"{OUT}/04_postprocessing_rules.png")
fig, ax = plt.subplots(figsize=(9, 4))
a, b = res["Today (one threshold 0.75)"], res["CHOSEN: + elephant cross-check"]
labels = ["Normal: found", "Normal: false alarms", "Phone: found", "Phone: false alarms"]
va = [a["normal"]["recall"], a["normal"]["neg_fp"], a["phone"]["recall"], a["phone"]["neg_fp"]]
vb = [b["normal"]["recall"], b["normal"]["neg_fp"], b["phone"]["recall"], b["phone"]["neg_fp"]]
x = range(4)
b1 = ax.bar([i - 0.2 for i in x], [v * 100 for v in va], 0.4, color="#7f8c8d", label="Today")
b2 = ax.bar([i + 0.2 for i in x], [v * 100 for v in vb], 0.4, color="#2a9d8f", label="New rules")
ax.bar_label(b1, fmt="%.1f"); ax.bar_label(b2, fmt="%.1f"); ax.set_xticks(list(x), labels); ax.set_ylabel("%"); ax.legend()
ax.set_title("Before vs after post-processing (held-out images)")
fig.tight_layout(); fig.savefig(f"{OUT}/05_before_after_rules.png")
for k, r in res.items():
    print(f"{k:34s} N R {r['normal']['recall']:.1%} FP {r['normal']['neg_fp']:.1%} | P R {r['phone']['recall']:.1%} FP {r['phone']['neg_fp']:.1%}")
