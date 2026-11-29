# WildGuard AI: handover

This PR records work done on 2026-11-28 to make the Jetson Nano pipeline run reliably and to measure
and improve detection accuracy. Everything was tested on the real Jetson Nano and backend that day.
The device-side changes are already deployed on the Jetson. This PR puts the same code into the repo.

## 1. What was wrong and what changed

| Problem | Cause | Fix | Files |
|---|---|---|---|
| Backend crashes on a fresh install: `ImportError: ... requires that the Python 'greenlet' library is installed` | SQLAlchemy 2.1 no longer pulls in `greenlet` | `sqlalchemy[asyncio]>=2.0.36` | `backend/app/requirements.txt` |
| Jetson camera died after about 100 s, retried, crash-looped; no detection ever reached the backend | Ultralytics plus torch used about 1.4 GB of the Nano's 4 GB shared memory. The box swapped, the first inference took over 3 minutes, and the Argus camera daemon timed out. | Plain TensorRT detector without torch. The model loads before the camera. The app exits fast on stream loss and the host loop resets `nvargus-daemon`. | `edge/jetson/src/trt_detector.py`, `detection_types.py`, `main.py`, `run_docker.sh` |
| Jetson code was not in git | - | Copied into the repo | `edge/jetson/` |
| Backend IP hard-coded; the PC's DHCP address changes | - | Jetson scans the local /24 for the WildGuard backend if the configured URL does not answer | `edge/jetson/src/logger.py` |
| Jetson API key in plain text in config, script and shell history | - | Key read from `/etc/wildguard/edge.env` (root, 600). Removed from all files. | `edge/jetson/config/config.yaml`, `run_docker.sh`, `wildguard-edge.service` |
| No auto-start | - | systemd service | `edge/jetson/wildguard-edge.service` |
| Many false alarms; elephants often missed or mislabelled | One global threshold; the model confuses elephants | COCO elephant cross-check plus per-species thresholds (elephant 0.90, tiger 0.75, leopard 0.80) | `edge/jetson/src/postfilter.py`, `backend/app/ai/detector.py` |
| Stale README note about `draw_boxes` duplicating detections | That code no longer exists | Note removed | `README.md` |

Results:
- **Jetson:** first frame after 12 s instead of over 3 minutes, no camera crash in 10+ minutes.
  14 FPS without the elephant check and 11.2 FPS with it. About 1 GB of RAM free instead of 324 MB.
  An end-to-end alert reached the backend and the SMS was sent.
- **Accuracy:** see `docs/detection-eval/README.md` for the graphs. On held-out images:

| | Before | After |
|---|---|---|
| Normal photos: animals found | 51.8% | **67.9%** |
| Normal photos: false alarms | 11.1% | **9.8%** |
| Phone-shown photos: animals found | 10.7% | **15.2%** |
| Phone-shown photos: false alarms | 32.8% | **20.9%** |

## 2. Run the backend and dashboard (PC)

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate
pip install -r app/requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
`--host 0.0.0.0` is required, otherwise the Jetson cannot reach the backend. On Windows, open the port once:
`netsh advfirewall firewall add rule name="WildGuard" dir=in action=allow protocol=TCP localport=8000`

```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

Optional backend settings in `backend/.env`:
- `API_SECRET_KEY=...`: the device key the Jetson sends as `X-Api-Key`.
- `WILDGUARD_CLASS_THRESHOLDS=elephant=0.9,tiger=0.75,leopard=0.8`: per-species thresholds. These are the defaults.

## 3. Set up a Jetson Nano from scratch

Tested on Jetson Nano 4 GB, JetPack 4.6.1 (L4T R32.7.1, TensorRT 8.2), IMX219 CSI camera.

```bash
# 1. Docker image with Ultralytics, OpenCV and TensorRT for JetPack 4
sudo apt install -y docker.io
sudo docker pull ultralytics/ultralytics:latest-jetson-jetpack4

# 2. Code
cp -r edge/jetson ~/wildguard-edge && cd ~/wildguard-edge

# 3. TensorRT engines (about 15 min each on a Nano; they are device-specific, so they are not committed)
/usr/src/tensorrt/bin/trtexec --onnx=models/best.onnx --saveEngine=models/best.engine --fp16 --workspace=1536
/usr/src/tensorrt/bin/trtexec --onnx=models/coco_yolov8n.onnx --saveEngine=models/coco_yolov8n.engine --fp16 --workspace=1024

# 4. Device key (must equal backend API_SECRET_KEY)
sudo mkdir -p /etc/wildguard
echo "WILDGUARD_API_KEY=<key>" | sudo tee /etc/wildguard/edge.env >/dev/null
sudo chmod 600 /etc/wildguard/edge.env

# 5. Set backend.url in config/config.yaml (auto-discovery covers IP changes on the same /24)

# 6. Start on boot: edit WorkingDirectory/ExecStart paths in wildguard-edge.service first
sudo cp wildguard-edge.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now wildguard-edge
```

To check it:
- `systemctl status wildguard-edge`
- `sudo docker logs $(sudo docker ps -q)` should show `Running | ... FPS` lines.
- The live annotated view is at `http://<jetson>:8088`.
- Test on still images inside the container: `python3 tests/pf_test.py tests/<image>.jpg`.

Keep the Nano lean. A browser or other heavy apps on the Nano bring back the memory starvation and the camera timeouts.

## 4. Current state of the deployed Jetson

- The `wildguard-edge` systemd service is enabled and running at about 11 FPS with the post-filter.
- The code lives in `~/Desktop/wildlife-animal-detection/wildlife-animal-detection`.
- Backups: `wildlife-animal-detection.bak-20261128` (before all changes) and `wg-bak-postfilter/` (before the post-filter).

## 5. Open items (not done)

1. **API key rotation is half done.** A new key is staged on the Jetson in `/etc/wildguard/edge.env.new`, but it is not active yet.
   To finish:
   - Put the new key in the backend PC's `backend/.env` as `API_SECRET_KEY` and restart uvicorn.
   - On the Jetson: `sudo mv /etc/wildguard/edge.env.new /etc/wildguard/edge.env && sudo systemctl restart wildguard-edge`.
   - The old key also still appears in Antigravity CLI logs under `~/.gemini/antigravity-cli/` on the Jetson. It stops mattering once rotated.
2. **The model itself is the remaining limit.** Tigers are only about 20% found, and phone-shown photos about 15%.
   Retraining data and scripts are prepared in `ml/` but were not run (see `ml/README.md`).
3. **SMS:** one registered user's phone number has no country code, so TextBee will not deliver to it. Fix it in the Control Panel.
4. **Optional stricter mode:** adding the COCO veto of people and common animals cuts normal false alarms to 3.0%,
   but animals found drop to 51.8%. It is evaluated but not enabled.
