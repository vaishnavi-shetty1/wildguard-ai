"""Build a YOLO training set from Open Images.

Classes: 0 elephant, 1 tiger, 2 leopard, 3 person, 4 other_animal.
Only classes 0-2 are used for alerts; 3-4 give the model an explicit "not a target" answer.
Sources: OI train split + the half of OI test positives that is NOT in the eval set.
"""
import csv, json, os, random, sys, collections, urllib.request, io
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np

OI, OUT = sys.argv[1], sys.argv[2]
names = {r[0]: r[1] for r in csv.reader(open(f"{OI}/classes.csv"))}
CLS = {"Elephant": 0, "Tiger": 1, "Leopard": 2,
       "Person": 3, "Man": 3, "Woman": 3, "Boy": 3, "Girl": 3}
OTHER = ["Cat", "Dog", "Lion", "Cheetah", "Lynx", "Deer", "Cattle", "Horse", "Monkey", "Bear", "Brown bear",
         "Fox", "Zebra", "Giraffe", "Rhinoceros", "Goat", "Sheep", "Hippopotamus", "Kangaroo", "Pig",
         "Squirrel", "Polar bear", "Panda", "Red panda", "Raccoon", "Camel", "Mule", "Bull", "Otter", "Hamster", "Rabbit"]
for o in OTHER:
    CLS[o] = 4
NEG_CAP = {"Lion": 1190, "Cheetah": 568, "Lynx": 223, "Cat": 900, "Dog": 700, "Person": 700, "Man": 200, "Woman": 200,
           "Deer": 400, "Cattle": 400, "Horse": 300, "Monkey": 400, "Bear": 353, "Fox": 484, "Zebra": 300,
           "Giraffe": 250, "Rhinoceros": 250, "Goat": 200, "Sheep": 200, "Mobile phone": 400, "Television": 250,
           "Squirrel": 150, "Pig": 150, "Kangaroo": 100, "Camel": 100, "Rabbit": 150}
code = {v: k for k, v in names.items()}

def load(path):
    boxes = collections.defaultdict(list); labels = collections.defaultdict(set)
    want = {code[n] for n in list(CLS) + list(NEG_CAP) if n in code}
    with open(path) as f:
        r = csv.reader(f); next(r)
        for row in r:
            if row[2] not in want:
                continue
            n = names[row[2]]
            labels[row[0]].add(n)
            if n in CLS:
                x1, x2, y1, y2 = map(float, row[4:8])
                boxes[row[0]].append((CLS[n], x1, y1, x2, y2))
    return boxes, labels

rng = random.Random(99)
eval_ids = set(json.load(open(f"{OUT}/../eval/meta.json")))
items = {}
for split, path in (("train", f"{OI}/train-bbox.csv"), ("test", f"{OI}/test-bbox.csv")):
    boxes, labels = load(path)
    pos = [i for i, b in boxes.items() if any(c <= 2 for c, *_ in b) and i not in eval_ids]
    for i in pos:
        items[i] = (split, boxes[i])
    if split == "train":
        for n, cap in NEG_CAP.items():
            cand = sorted(i for i, l in labels.items() if n in l and not ({"Elephant", "Tiger", "Leopard"} & l))
            rng.shuffle(cand)
            for i in cand[:cap]:
                items.setdefault(i, (split, boxes.get(i, [])))
    print(split, "items so far", len(items), flush=True)

os.makedirs(f"{OUT}/images", exist_ok=True); os.makedirs(f"{OUT}/labels", exist_ok=True)

def fetch(kv):
    i, (split, b) = kv
    ip, lp = f"{OUT}/images/{i}.jpg", f"{OUT}/labels/{i}.txt"
    if not os.path.exists(ip):
        try:
            data = urllib.request.urlopen(f"https://open-images-dataset.s3.amazonaws.com/{split}/{i}.jpg", timeout=30).read()
            img = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
            if img is None:
                return 0
            h, w = img.shape[:2]; s = 1024 / max(h, w)
            if s < 1:
                img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
            cv2.imwrite(ip, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        except Exception:
            return 0
    with open(lp, "w") as f:
        for c, x1, y1, x2, y2 in b[:40]:
            f.write(f"{c} {(x1+x2)/2:.6f} {(y1+y2)/2:.6f} {x2-x1:.6f} {y2-y1:.6f}\n")
    return 1

with ThreadPoolExecutor(48) as pool:
    ok = sum(pool.map(fetch, items.items()))
cnt = collections.Counter()
for i, (s, b) in items.items():
    cs = {c for c, *_ in b}
    if not cs:
        cnt["background"] += 1
    for c in cs:
        cnt[c] += 1
print("downloaded", ok, "of", len(items), "images per class", dict(cnt))
