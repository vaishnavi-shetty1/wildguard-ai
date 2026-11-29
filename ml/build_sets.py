"""Pick Open Images ids for a frozen eval set and a train pool, download images.

eval  = all OI validation positives + half of OI test positives (seeded) + negatives from validation.
train = other half of OI test positives + OI test negatives (+ OI train later).
Negative images contain none of the three target classes.
"""
import csv, json, random, sys, os, collections, urllib.request
from concurrent.futures import ThreadPoolExecutor

OI = sys.argv[1]; OUT = sys.argv[2]
TARGET = {"Elephant": "elephant", "Tiger": "tiger", "Leopard": "leopard"}
NEG = {"Cat": 40, "Dog": 40, "Person": 80, "Lion": 40, "Cheetah": 40, "Deer": 40, "Cattle": 40,
       "Horse": 40, "Monkey": 40, "Bear": 40, "Lynx": 40, "Fox": 40, "Zebra": 30, "Giraffe": 30,
       "Goat": 30, "Sheep": 30, "Rhinoceros": 30, "Mobile phone": 40, "Television": 30}
ids = {r[0]: r[1] for r in csv.reader(open(f"{OI}/classes.csv"))}

def load(split):
    boxes = collections.defaultdict(lambda: collections.defaultdict(list))
    with open(f"{OI}/{split}-bbox.csv") as f:
        r = csv.reader(f); next(r)
        for row in r:
            n = ids.get(row[2])
            if n is None:
                continue
            x1, x2, y1, y2 = map(float, row[4:8])
            boxes[row[0]][n].append([x1, y1, x2, y2])
    return boxes

rng = random.Random(1234)
sets = {"eval": {}, "train": {}}
for split in ("validation", "test"):
    b = load("val" if split == "validation" else "test")
    pos = [i for i, c in b.items() if any(t in c for t in TARGET)]
    pos.sort(); rng.shuffle(pos)
    if split == "validation":
        ev, tr = pos, []
    else:
        ev, tr = pos[: len(pos) // 2], pos[len(pos) // 2:]
    for dest, lst in (("eval", ev), ("train", tr)):
        for i in lst:
            sets[dest][i] = {"split": split, "boxes": {TARGET[t]: v for t, v in b[i].items() if t in TARGET},
                             "labels": sorted(b[i].keys())}
    # negatives: images with none of the targets
    for name, n in NEG.items():
        cand = sorted(i for i, c in b.items() if name in c and not any(t in c for t in TARGET))
        rng.shuffle(cand)
        dest = "eval" if split == "validation" else "train"
        k = n if dest == "eval" else n * 3
        for i in cand[:k]:
            sets[dest].setdefault(i, {"split": split, "boxes": {}, "labels": sorted(b[i].keys()), "neg": name})

def fetch(item):
    i, meta, dest = item
    p = f"{OUT}/{dest}/images/{i}.jpg"
    if os.path.exists(p) and os.path.getsize(p) > 1000:
        return True
    url = f"https://open-images-dataset.s3.amazonaws.com/{meta['split']}/{i}.jpg"
    try:
        urllib.request.urlretrieve(url, p)
        return True
    except Exception as e:
        return False

for dest in sets:
    os.makedirs(f"{OUT}/{dest}/images", exist_ok=True)
items = [(i, m, dest) for dest in sets for i, m in sets[dest].items()]
with ThreadPoolExecutor(32) as pool:
    ok = list(pool.map(fetch, items))
for dest in sets:
    json.dump(sets[dest], open(f"{OUT}/{dest}/meta.json", "w"))
    pos = collections.Counter(k for m in sets[dest].values() for k in m["boxes"])
    neg = sum(1 for m in sets[dest].values() if not m["boxes"])
    print(dest, "positives", dict(pos), "negatives", neg)
print("downloaded", sum(ok), "of", len(ok))
