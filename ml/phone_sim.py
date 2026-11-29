"""Render each image as if shown on a phone screen and filmed by the camera.

Output: <set>/phone/images/<id>.jpg and <set>/phone/meta.json with transformed boxes (normalized xyxy).
Effects: screen in a dark bezel, gamma/tint, moire, glare, perspective + rotation, background,
defocus blur, sensor noise, JPEG.
"""
import json, os, sys, random
import numpy as np, cv2

SRC = sys.argv[1]; SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
meta = json.load(open(f"{SRC}/meta.json"))
os.makedirs(f"{SRC}/phone/images", exist_ok=True)
rng = random.Random(SEED); nrng = np.random.default_rng(SEED)
ids = sorted(meta)
bg_pool = [i for i in ids if not meta[i]["boxes"]]
OUT_W, OUT_H = 1280, 720

def screen(img):
    h, w = img.shape[:2]
    # phone screens are ~19.5:9; landscape or portrait
    portrait = rng.random() < 0.4
    sw, sh = (540, 1170) if portrait else (1170, 540)
    s = min(sw / w, sh / h)
    nw, nh = int(w * s), int(h * s)
    scr = np.zeros((sh, sw, 3), np.uint8)
    ox, oy = (sw - nw) // 2, (sh - nh) // 2
    scr[oy:oy + nh, ox:ox + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    f = scr.astype(np.float32) / 255
    f = f ** rng.uniform(0.8, 1.25)
    f *= np.array([rng.uniform(0.9, 1.1), rng.uniform(0.92, 1.05), rng.uniform(0.95, 1.15)])
    if rng.random() < 0.7:  # moire / subpixel pattern
        yy, xx = np.mgrid[0:sh, 0:sw]
        ang = rng.uniform(0, np.pi); fr = rng.uniform(0.15, 0.6)
        f *= (1 - rng.uniform(0.03, 0.12) * (0.5 + 0.5 * np.sin(fr * (xx * np.cos(ang) + yy * np.sin(ang)))))[..., None]
    if rng.random() < 0.6:  # glare
        cx, cy = rng.uniform(0, sw), rng.uniform(0, sh); r = rng.uniform(0.3, 0.9) * max(sw, sh)
        yy, xx = np.mgrid[0:sh, 0:sw]
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)) * rng.uniform(0.1, 0.45)
        f = f + g[..., None]
    scr = np.clip(f * 255, 0, 255).astype(np.uint8)
    b = rng.randint(14, 40)  # bezel
    ph = cv2.copyMakeBorder(scr, b, b, b, b, cv2.BORDER_CONSTANT, value=(rng.randint(5, 40),) * 3)
    return ph, (ox + b, oy + b, nw, nh, s)

def render(i):
    img = cv2.imread(f"{SRC}/images/{i}.jpg")
    if img is None:
        return None
    h, w = img.shape[:2]
    ph, (ox, oy, nw, nh, s) = screen(img)
    PH, PW = ph.shape[:2]
    bg = cv2.imread(f"{SRC}/images/{rng.choice(bg_pool)}.jpg")
    bg = cv2.resize(bg, (OUT_W, OUT_H)); bg = cv2.GaussianBlur(bg, (0, 0), rng.uniform(4, 12))
    bg = (bg * rng.uniform(0.4, 0.9)).astype(np.uint8)
    frac = rng.uniform(0.35, 0.85)  # phone width/height relative to frame
    sc = frac * min(OUT_W / PW, OUT_H / PH)
    cw, ch = PW * sc, PH * sc
    cx, cy = rng.uniform(cw / 2, OUT_W - cw / 2), rng.uniform(ch / 2, OUT_H - ch / 2)
    src = np.float32([[0, 0], [PW, 0], [PW, PH], [0, PH]])
    j = 0.08 * min(cw, ch)
    ang = np.deg2rad(rng.uniform(-15, 15))
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
    base = np.array([[-cw / 2, -ch / 2], [cw / 2, -ch / 2], [cw / 2, ch / 2], [-cw / 2, ch / 2]]) @ R.T
    dst = np.float32(base + [cx, cy] + nrng.uniform(-j, j, (4, 2)))
    M = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(ph, M, (OUT_W, OUT_H))
    mask = cv2.warpPerspective(np.full((PH, PW), 255, np.uint8), M, (OUT_W, OUT_H))
    out = np.where(mask[..., None] > 0, warped, bg)
    if rng.random() < 0.7:
        out = cv2.GaussianBlur(out, (0, 0), rng.uniform(0.6, 2.0))
    out = np.clip(out + nrng.normal(0, rng.uniform(2, 7), out.shape), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(55, 90)])
    out = cv2.imdecode(buf, 1)
    boxes = {}
    for sp, bl in meta[i]["boxes"].items():
        for x1, y1, x2, y2 in bl:
            pts = np.float32([[x1 * w * s + ox, y1 * h * s + oy], [x2 * w * s + ox, y1 * h * s + oy],
                              [x2 * w * s + ox, y2 * h * s + oy], [x1 * w * s + ox, y2 * h * s + oy]])
            t = cv2.perspectiveTransform(pts[None], M)[0]
            bx = [t[:, 0].min() / OUT_W, t[:, 1].min() / OUT_H, t[:, 0].max() / OUT_W, t[:, 1].max() / OUT_H]
            boxes.setdefault(sp, []).append([float(np.clip(v, 0, 1)) for v in bx])
    cv2.imwrite(f"{SRC}/phone/images/{i}.jpg", out)
    m = dict(meta[i]); m["boxes"] = boxes
    return i, m

out = {}
for i in ids:
    r = render(i)
    if r:
        out[r[0]] = r[1]
json.dump(out, open(f"{SRC}/phone/meta.json", "w"))
print("phone images", len(out))
