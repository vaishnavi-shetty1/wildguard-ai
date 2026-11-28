# WildGuard edge detector (Jetson Nano)

CSI camera -> TensorRT YOLO -> N-of-W frame confirmation -> `POST /api/v1/detections` on the WildGuard backend.
Also serves the annotated live view as MJPEG on port 8088.

Tested on a Jetson Nano 4 GB, JetPack 4.6.1 (L4T R32.7.1, TensorRT 8.2), IMX219 CSI camera,
inside the `ultralytics/ultralytics:latest-jetson-jetpack4` container (Python 3.8).

## Layout

| Path | Purpose |
|---|---|
| `src/main.py` | Main loop. Loads and warms up the model **before** opening the camera. |
| `src/trt_detector.py` | Plain TensorRT + libcudart (ctypes) detector. No torch import. Used for `.engine` models. |
| `src/detector.py` | Ultralytics detector. Used for `.onnx` / `.pt` models, or with `model.backend: ultralytics`. |
| `src/camera.py` | `gst-launch` nvarguscamerasrc pipeline read through a pipe. |
| `src/confirmer.py` | Needs `need` hits in the last `window` frames before an alert fires. |
| `src/logger.py` | Posts confirmed detections. Finds the backend on the local /24 if its IP changed. |
| `src/streamer.py` | MJPEG live view on :8088. |
| `config/config.yaml` | Model, camera, confirmation and backend settings. |
| `run_docker.sh` | Host supervisor: resets `nvargus-daemon` and restarts the container whenever it exits. |

## Build the engines (once, on the Jetson)

```bash
/usr/src/tensorrt/bin/trtexec --onnx=models/best.onnx --saveEngine=models/best.engine --fp16 --workspace=1536
/usr/src/tensorrt/bin/trtexec --onnx=models/coco_yolov8n.onnx --saveEngine=models/coco_yolov8n.engine --fp16 --workspace=1024
```

`coco_yolov8n` is the elephant cross-check used by `src/postfilter.py` (per-species thresholds + COCO elephant check). See `wildguard-docs/README.md` for how the rules were chosen.

The engine is specific to the device and TensorRT version, so it is not committed.

## Run

```bash
WILDGUARD_API_KEY=<same value as backend API_SECRET_KEY> bash run_docker.sh [BACKEND_IP_OR_URL]
```

Without a backend argument, `backend.url` from `config/config.yaml` is tried first. If it does not
answer as a WildGuard backend, the local subnet is scanned for one on port 8000.

## Why the TensorRT backend matters

Loading the engine through Ultralytics imports torch and used about 1.4 GB of the Nano's 4 GB
shared CPU/GPU memory. The system then swapped heavily, the first inference took about 4 minutes,
and the Argus camera daemon timed out (`(Argus) Error Timeout`, `streaming stopped, reason error (-5)`).
With `trt_detector.py` the model is ready in about 12 s and the loop holds about 14 FPS.

After an Argus timeout, restarting the pipeline inside the process does not recover: only a
`nvargus-daemon` reset does. `main.py` therefore exits after about 3 s without frames, and
`run_docker.sh` resets the daemon and starts again.

## Start on boot

```bash
sudo cp wildguard-edge.service /etc/systemd/system/   # edit the paths inside first
sudo systemctl daemon-reload && sudo systemctl enable --now wildguard-edge
```

Put the API key in `/etc/wildguard/edge.env` (owner root, mode 600) as one line:
`WILDGUARD_API_KEY=...`. It must equal the backend `API_SECRET_KEY`.

## Test the detector on still images

```bash
python3 tests/trt_test.py path/to/image1.jpg path/to/image2.jpg
```
