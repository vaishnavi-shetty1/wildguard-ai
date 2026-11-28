import os, random, sys
W = sys.argv[1]; FT = f"{W}/data/ft"
for s in ("train", "val"):
    os.makedirs(f"{FT}/{s}/images", exist_ok=True); os.makedirs(f"{FT}/{s}/labels", exist_ok=True)
pairs = []
for src in ("train_yolo", "train_phone"):
    d = f"{W}/data/{src}"
    for f in os.listdir(f"{d}/images"):
        i = f[:-4]
        if os.path.exists(f"{d}/labels/{i}.txt"):
            pairs.append((d, i))
random.Random(5).shuffle(pairs)
val = set(pairs[:400])
n = {"train": 0, "val": 0}
for d, i in pairs:
    s = "val" if (d, i) in val else "train"
    dst = f"{FT}/{s}/images/{i}.jpg"
    if not os.path.exists(dst):
        os.symlink(f"{d}/images/{i}.jpg", dst)
    remap = {0: 0, 1: 2, 2: 1}  # ours: 0 elephant 1 tiger 2 leopard -> best.pt: 0 Elephant 1 Leopard 2 Tiger
    keep = [f"{remap[int(l.split()[0])]} " + " ".join(l.split()[1:]) + chr(10) for l in open(f"{d}/labels/{i}.txt") if l.split() and int(l.split()[0]) <= 2]
    open(f"{FT}/{s}/labels/{i}.txt", "w").writelines(keep)
    n[s] += 1
open(f"{FT}/data.yaml", "w").write(f"path: {FT}\ntrain: train/images\nval: val/images\nnames:\n  0: Elephant\n  1: Leopard\n  2: Tiger\n")
print(n)
