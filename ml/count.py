import csv, sys, collections
ids = {}
for row in csv.reader(open(sys.argv[1] + "/classes.csv")):
    ids[row[0]] = row[1]
want = set(sys.argv[2].split(","))
for split in sys.argv[3:]:
    imgs = collections.defaultdict(set)
    with open(f"{sys.argv[1]}/{split}-bbox.csv") as f:
        r = csv.reader(f); next(r)
        for row in r:
            n = ids.get(row[2])
            if n in want:
                imgs[n].add(row[0])
    print(split, {k: len(v) for k, v in sorted(imgs.items())})
