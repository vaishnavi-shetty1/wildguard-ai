# WildGuard AI: what was fixed, how it was measured

Date: 2026-11-28. Everything below was measured on this date. The numbers come from the scripts in `ml/`, so every result can be reproduced (see `ml/README.md`).

## 1. Jetson Nano pipeline

![Jetson before vs after](graphs/00_jetson_before_after.png)

**Problem:** the CSI camera stream died after about 100 s, retried 10 times, then the container
restarted. No detection ever reached the backend.

**Root cause:** loading the TensorRT engine through Ultralytics imports torch, which used about 1.4 GB
of the Nano's 4 GB shared CPU/GPU memory. The box swapped to the SD card (I/O wait 80%, load
average 19). The first inference took over 3 minutes, and the Argus camera daemon timed out
(`(Argus) Error Timeout`, `streaming stopped, reason error (-5)`).

**Fixes:**
- `src/trt_detector.py`: runs the engine with plain TensorRT and ctypes calls into libcudart, with no torch import.
  Same output as Ultralytics (tiger 0.759, elephant 0.742 on the test photos).
- The model loads and warms up before the camera opens.
- On stream loss the app exits after about 3 s, and the host loop resets `nvargus-daemon`.
- A systemd service (`wildguard-edge`) starts it on boot and restarts it on crash.
- Closed Chromium and the agy session on the Jetson (about 590 MB RAM).
- The backend URL is auto-discovered on the local /24 when the PC's DHCP address changes.
- The API key moved to `/etc/wildguard/edge.env` (root, mode 600). It was removed from config, scripts and history.

**Result:** first frame after 12 s instead of over 3 minutes. Steady 14 FPS, no camera crash in a 10+ min test.
Free RAM about 1 GB instead of 324 MB. An end-to-end alert was verified: detection #1062 was stored and the SMS was sent.

## 2. Is the downloaded model better?

`best_iter3_n_tuned.pt.zip` has the **same SHA-256** as the `best.pt` already in the repo and on the
Jetson (`5b7e0ce6...`). It is the same model, so there is nothing to switch.

## 3. How accuracy was measured

- **Eval set:** Open Images V7 boxes, human-verified. Validation split, plus half of the test split chosen with a fixed seed.
  It has 236 images with elephant, tiger or leopard (97 / 45 / 105 boxes) and 611 images with **none** of them:
  people, dogs, cats, lions, cheetahs, lynx, deer, cattle, horses, monkeys, bears, zebras, phones, TVs and more.
- **"Phone" condition:** every eval image is rendered as if shown on a phone screen and filmed:
  bezel, perspective tilt, moire, glare, blur, noise, JPEG artifacts and a random background
  (`phone_sim.py`).
- **Found** = an image counts as found if a box of the right species overlaps the true box (IoU >= 0.3).
  **False alarm** = any target box on an image that has no target animal.
- Rules were chosen on one half of the eval images (split by hash) and are reported on the other half.

## 4. Current model, as-is

![recall vs false alarms](graphs/01_recall_vs_false_alarms.png)
![per species](graphs/02_per_species_recall.png)
![false alarms by category](graphs/03_false_alarms_by_category.png)

- On normal photos, threshold 0.75 finds about 50% of target animals with about 11% false alarms.
- **Tiger is weak** (about 20% found). **Leopard is strong** (about 70-95%).
- On phone-shown photos the model is weak: about 10% found, and false alarms are high, because the
  screen itself gets called an animal.
- Most false alarms come from dogs, zebras, cats, people and other big cats.

## 5. Post-processing rules (model unchanged)

![rules](graphs/04_postprocessing_rules.png)
![before after](graphs/05_before_after_rules.png)

Options tried: per-species thresholds, a COCO yolov8n **elephant cross-check**, a COCO **veto** of
person/dog/cat/horse/cow/sheep/bear/zebra/giraffe/bird boxes, a **zoom re-check** (re-run the detector on the
crop), and a minimum box size.

**Chosen:** elephant cross-check plus thresholds elephant 0.90, tiger 0.75, leopard 0.80.
When the COCO model sees an elephant overlapping a candidate, the candidate becomes "elephant" with
confidence 0.9. The COCO model only runs on frames that already have a candidate.

| Held-out images | Today (0.75) | New rules |
|---|---|---|
| Normal photos found | 51.8% | **67.9%** |
| Normal false alarms | 11.1% | **9.8%** |
| Phone photos found | 10.7% | **15.2%** |
| Phone false alarms | 32.8% | **20.9%** |

- The COCO veto cuts normal false alarms to 3.0%, but finds fewer animals (51.8%). It is not used, but it
  is an option if false alarms matter more than misses.
- A tiger threshold of 0.90 would cut false alarms further but miss about 98% of tigers, so 0.75 is kept.
- On the Jetson, an alert also needs the same species in 4 of 5 consecutive frames. That removes
  most single-frame false alarms in live video; these still-image numbers do not include that gain.

On the Jetson the COCO check runs at most every 3rd frame and reuses its boxes for 0.5 s or less.
Running it every frame dropped the pipeline from 14 to 6.6 FPS. Throttled, it runs at 11.2 FPS (measured live).
Raising the candidate level instead would have cost recall: at 0.25, normal photos found drops from 67.9% to 62.5%.

Applied in: backend `backend/app/ai/detector.py` (dashboard live monitor) and Jetson
`src/postfilter.py` + `config/config.yaml`.

## 6. What post-processing cannot fix

Phone-shown photos and tigers need a better model. Training data is already prepared for that:
`data/train_yolo` (12,678 Open Images, with explicit person and other-animal negatives) and
`data/train_phone` (phone-screen renders). Retraining was not done in this session.
