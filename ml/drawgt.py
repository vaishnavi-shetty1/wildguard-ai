import sys, json, cv2
m = json.load(open(sys.argv[1])); out = sys.argv[2]
ims = []
for i in sys.argv[3:]:
    im = cv2.imread(sys.argv[1].replace("meta.json", "images/") + i + ".jpg"); h, w = im.shape[:2]
    for sp, bl in m[i]["boxes"].items():
        for x1, y1, x2, y2 in bl:
            cv2.rectangle(im, (int(x1*w), int(y1*h)), (int(x2*w), int(y2*h)), (0, 255, 0), 3)
            cv2.putText(im, sp, (int(x1*w), int(y1*h) + 30), 0, 1, (0, 255, 0), 2)
    ims.append(cv2.resize(im, (640, 360)))
cv2.imwrite(out, cv2.vconcat(ims))
