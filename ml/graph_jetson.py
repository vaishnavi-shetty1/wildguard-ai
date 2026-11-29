import sys, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
OUT = sys.argv[1]
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})
fig, axs = plt.subplots(1, 3, figsize=(12, 3.8))
data = [("Time to first processed frame (s)", 193, 12), ("Free RAM while running (MB)", 324, 1003), ("Camera uptime before crash (s)", 99, 600)]
for ax, (t, a, b) in zip(axs, data):
    bars = ax.bar(["Before\n(Ultralytics+torch)", "After\n(plain TensorRT)"], [a, b], color=["#e76f51", "#2a9d8f"])
    ax.bar_label(bars); ax.set_title(t, fontsize=10)
axs[2].text(1, 600, "no crash in\n10+ min test", ha="center", va="bottom", fontsize=8)
fig.suptitle("Jetson Nano edge pipeline: before vs after fix (measured 2026-11-28)")
fig.tight_layout(); fig.savefig(f"{OUT}/00_jetson_before_after.png")
