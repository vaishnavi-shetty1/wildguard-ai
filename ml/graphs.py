"""Make documentation graphs. Usage: graphs.py OUTDIR THR label=scores.json [label=scores.json ...]"""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
OUT, THR = sys.argv[1], float(sys.argv[2])
runs = [(a.rsplit("=", 1)[0], json.load(open(a.rsplit("=", 1)[1]))) for a in sys.argv[3:]]
plt.rcParams.update({"figure.dpi": 130, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False})
COL = ["#7f8c8d", "#2a9d8f", "#e76f51", "#264653"]

def row(r, t):
    return min(r, key=lambda x: abs(x["thr"] - t))

# 1. recall vs false alarms, both conditions
fig, axs = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
for ax, cond, title in zip(axs, ("normal", "phone"), ("Normal photos", "Photo shown on a phone screen")):
    for (lab, s), c in zip(runs, COL):
        r = s[cond]
        ax.plot([x["neg_fp"] * 100 for x in r], [x["recall"] * 100 for x in r], "-o", ms=3, color=c, label=lab)
        p = row(r, THR); ax.plot(p["neg_fp"] * 100, p["recall"] * 100, "*", ms=14, color=c)
    ax.set_title(title); ax.set_xlabel("False alarms on images with NO target animal (%)")
    ax.set_xlim(0, 100); ax.set_ylim(0, 100)
axs[0].set_ylabel("Target animals found (%)"); axs[0].legend(loc="lower right")
fig.suptitle(f"Detection vs false alarms (star = confidence threshold {THR})")
fig.tight_layout(); fig.savefig(f"{OUT}/01_recall_vs_false_alarms.png"); plt.close(fig)

# 2. per-species recall at THR
fig, axs = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
sp = ["elephant", "tiger", "leopard"]; w = 0.8 / len(runs)
for ax, cond in zip(axs, ("normal", "phone")):
    for k, ((lab, s), c) in enumerate(zip(runs, COL)):
        p = row(s[cond], THR)
        bars = ax.bar([i + k * w for i in range(3)], [p["per"][x] * 100 for x in sp], w, color=c, label=lab)
        ax.bar_label(bars, fmt="%.0f", fontsize=8)
    ax.set_xticks([i + w * (len(runs) - 1) / 2 for i in range(3)], sp); ax.set_ylim(0, 105)
    ax.set_title(f"{cond} images, threshold {THR}")
axs[0].set_ylabel("Found (%)"); axs[0].legend()
fig.tight_layout(); fig.savefig(f"{OUT}/02_per_species_recall.png"); plt.close(fig)

# 3. false alarms by what was actually in the image
fig, axs = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
for ax, cond in zip(axs, ("normal", "phone")):
    cats = sorted({c for _, s in runs for c in row(s[cond], THR)["negfp"]} | {"Person", "Dog", "Cat", "Lion", "Cheetah"})
    for k, ((lab, s), c) in enumerate(zip(runs, COL)):
        p = row(s[cond], THR)["negfp"]
        ax.barh([i + k * w for i in range(len(cats))], [p.get(x, 0) for x in cats], w, color=c, label=lab)
    ax.set_yticks([i + w * (len(runs) - 1) / 2 for i in range(len(cats))], cats)
    ax.set_title(f"False alarms by real content ({cond}, thr {THR})"); ax.set_xlabel("images wrongly alerted")
axs[0].legend()
fig.tight_layout(); fig.savefig(f"{OUT}/03_false_alarms_by_category.png"); plt.close(fig)
print("graphs written")
