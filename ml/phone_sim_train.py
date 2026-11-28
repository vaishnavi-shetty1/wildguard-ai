"""Render each image as if shown on a phone screen and filmed by the camera.

Output: <set>/phone/images/<id>.jpg and <set>/phone/meta.json with transformed boxes (normalized xyxy).
Effects: screen in a dark bezel, gamma/tint, moire, glare, perspective + rotation, background,
defocus blur, sensor noise, JPEG.
"""
import json, os, sys, random
import numpy as np, cv2

SRC = sys.argv[1]; DST = sys.argv[2]; SEED = int(sys.argv[3]); NEG_FRAC = float(sys.argv[4])
rng = random.Random(SEED); nrng = np.random.default_rng(SEED)
os.makedirs(f"{DST}/images", exist_ok=True); os.makedirs(f"{DST}/labels", exist_ok=True)
def read_labels(i):
    out = []
    for line in open(f"{SRC}/labels/{i}.txt"):
        c, cx, cy, w, h = line.split()
        cx, cy, w, h = map(float, (cx, cy, w, h))
        out.append((int(c), cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return out
all_ids = sorted(f[:-4] for f in os.listdir(f"{SRC}/images"))
labels = {i: read_labels(i) for i in all_ids}
pos_ids = [i for i in all_ids if any(c <= 2 for c, *_ in labels[i])]
neg_ids = [i for i in all_ids if not any(c <= 2 for c, *_ in labels[i])]
bg_pool = [i for i in neg_ids if not labels[i]] + neg_ids[:2000]
ids = pos_ids + rng.sample(neg_ids, int(len(neg_ids) * NEG_FRAC))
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
    lines = []
    for c, x1, y1, x2, y2 in labels[i]:
        if True:
            pts = np.float32([[x1 * w * s + ox, y1 * h * s + oy], [x2 * w * s + ox, y1 * h * s + oy],
                              [x2 * w * s + ox, y2 * h * s + oy], [x1 * w * s + ox, y2 * h * s + oy]])
            t = cv2.perspectiveTransform(pts[None], M)[0]
            bx = [t[:, 0].min() / OUT_W, t[:, 1].min() / OUT_H, t[:, 0].max() / OUT_W, t[:, 1].max() / OUT_H]
            bx = [float(np.clip(v, 0, 1)) for v in bx]
            if (bx[2] - bx[0]) * OUT_W >= 8 and (bx[3] - bx[1]) * OUT_H >= 8:
                lines.append(f"{c} {(bx[0]+bx[2])/2:.6f} {(bx[1]+bx[3])/2:.6f} {bx[2]-bx[0]:.6f} {bx[3]-bx[1]:.6f}")
    cv2.imwrite(f"{DST}/images/phone_{i}.jpg", out)
    open(f"{DST}/labels/phone_{i}.txt", "w").write(chr(10).join(lines) + (chr(10) if lines else ""))
    return i, len(lines)

from concurrent.futures import ThreadPoolExecutor
n = 0
for r in map(render, ids):
    n += r is not None
print("phone images", n, "positives", len(pos_ids))
