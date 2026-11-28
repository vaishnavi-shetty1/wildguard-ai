"""WildGuard Jetson: CSI camera -> YOLO (TensorRT) -> confirm -> FastAPI."""

from __future__ import annotations

import logging
import os
import signal
import time
from pathlib import Path

# Ensure Ultralytics doesn't attempt to pip install/upgrade packages on Jetson
os.environ.setdefault("ULTRALYTICS_SKIP_REQUIREMENTS_CHECKS", "1")

import numpy as np

# NumPy compatibility patch for TensorRT bindings on JetPack
if "bool" not in np.__dict__:
    np.bool = bool
if "int" not in np.__dict__:
    np.int = int
if "float" not in np.__dict__:
    np.float = float

import cv2
import yaml

from camera import Camera
from confirmer import FrameConfirmer
from postfilter import PostFilter
from logger import DetectionLogger
from streamer import MJPEGServer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
log = logging.getLogger("wildguard.jetson")

# Handle SIGTERM gracefully so camera release always runs
def _sigterm_handler(signum, frame):
    raise KeyboardInterrupt

signal.signal(signal.SIGTERM, _sigterm_handler)

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "config.yaml"
MAX_CAMERA_FAILS = 5  # ~3 s without frames: exit so the host loop resets nvargus-daemon.
# Restarting gst-launch inside this process never recovers: after an Argus
# timeout the camera daemon itself is stuck and only a daemon reset helps.

COLORS = {
    "elephant": (0, 165, 255),
    "tiger": (0, 140, 255),
    "leopard": (0, 215, 255),
}


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def draw_dets(frame, dets, fps: float):
    for d in dets:
        x1, y1, x2, y2 = map(int, d.bbox_xyxy)
        color = COLORS.get(d.species, (0, 255, 0))
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        label = f"{d.species} {d.confidence:.2f}"
        cv2.putText(
            frame, label, (x1, max(20, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA,
        )
    cv2.putText(
        frame, f"FPS {fps:.1f}", (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA,
    )
    return frame


def main() -> None:
    cfg = load_config()
    m, c, conf_cfg, b = cfg["model"], cfg["camera"], cfg["confirm"], cfg["backend"]
    disp = cfg.get("display", {})

    api_key = os.environ.get("WILDGUARD_API_KEY") or b.get("api_key", "")
    backend_url = os.environ.get("WILDGUARD_BACKEND_URL") or b.get("url", "")
    if not api_key:
        log.warning("No API key set (WILDGUARD_API_KEY); backend posts will be rejected")

    model_path = str((ROOT / m["path"]).resolve())
    backend = str(m.get("backend", "auto")).lower()
    if backend == "auto":
        backend = "tensorrt" if model_path.endswith(".engine") else "ultralytics"
    if backend == "tensorrt":
        # Plain TensorRT + libcudart: no torch import, several hundred MB less RAM.
        from trt_detector import TrtDetector as DetectorClass
    else:
        from detector import WildlifeDetector as DetectorClass
    log.info("Loading detector (%s backend) before opening the camera...", backend)
    # The model loads and warms up BEFORE the camera opens. Opening the CSI
    # camera first left the Argus session idle during a multi-minute model
    # load, and the camera daemon timed out.
    detector = DetectorClass(
        model_path=model_path,
        imgsz=int(m.get("imgsz", 640)),
        conf=float(m.get("conf", 0.75)),
        iou=float(m.get("iou", 0.45)),
        device=m.get("device", 0),
        species_map=cfg.get("species_map") or {},
        class_names=m.get("class_names"),
    )
    pf_cfg = cfg.get("postfilter") or {}
    checker = None
    ec = pf_cfg.get("elephant_check") or {}
    if ec.get("enabled", True) and ec.get("model") and backend == "tensorrt":
        ec_path = str((ROOT / ec["model"]).resolve())
        if os.path.exists(ec_path):
            from trt_detector import TrtDetector
            # COCO class 20 = elephant; every other COCO class is ignored.
            checker = TrtDetector(model_path=ec_path, imgsz=640, conf=float(ec.get("conf", 0.35)),
                                  iou=0.45, class_names={20: "elephant"})
            log.info("Elephant cross-check enabled (%s)", ec_path)
        else:
            log.warning("Elephant cross-check model missing: %s", ec_path)
    postfilter = PostFilter(
        thresholds=pf_cfg.get("thresholds"),
        elephant_checker=checker,
        check_iou=float(ec.get("iou", 0.3)),
        check_every=int(ec.get("every_n_frames", 3)),
        max_age_s=float(ec.get("max_age_s", 0.5)),
    )
    camera = Camera(
        index=int(c.get("index", 0)),
        width=int(c.get("width", 1280)),
        height=int(c.get("height", 720)),
        fps=int(c.get("fps", 15)),
    )
    confirmer = FrameConfirmer(
        need=int(conf_cfg.get("need", 4)),
        window=int(conf_cfg.get("window", 5)),
        min_confidence=float(conf_cfg.get("min_confidence", 0.75)),
    )
    logger_client = DetectionLogger(
        backend_url=backend_url,
        api_key=api_key,
        device_id=b.get("device_id", "jetson-01"),
        timeout_sec=float(b.get("timeout_sec", 10)),
        send_thumbnail=bool(b.get("send_thumbnail", True)),
        thumbnail_max_side=int(b.get("thumbnail_max_side", 320)),
        thumbnail_jpeg_quality=int(b.get("thumbnail_jpeg_quality", 70)),
    )
    streamer = MJPEGServer(port=8088)

    show = bool(disp.get("show_window", True)) and bool(os.environ.get("DISPLAY"))
    if show:
        try:
            cv2.namedWindow("probe")
            cv2.destroyWindow("probe")
        except cv2.error:
            log.warning("OpenCV has no GUI support; running headless")
            show = False
    win = disp.get("window_name", "WildGuard Jetson")
    log.info("Start | model=%s | backend=%s | display=%s", model_path, backend_url, show)

    fps = 0.0
    fails = 0
    frame_count = 0
    last_log_time = time.time()
    try:
        while True:
            frame = camera.read()
            if frame is None:
                fails += 1
                if fails >= MAX_CAMERA_FAILS:
                    log.error("Camera stream lost; exiting for auto-recovery")
                    break
                time.sleep(0.1)
                continue
            fails = 0
            frame_count += 1

            t0 = time.perf_counter()
            dets = postfilter.apply(frame, detector.predict(frame))
            dt = time.perf_counter() - t0
            fps = 0.9 * fps + 0.1 * (1.0 / dt if dt > 0 else 0.0)

            # Periodic status logging
            now = time.time()
            if now - last_log_time >= 5.0:
                log.info("Running | %d frames processed | %.1f FPS", frame_count, fps)
                last_log_time = now

            top = dets[0] if dets else None
            species = top.species if top else None
            confidence = top.confidence if top else 0.0

            event = confirmer.update(species, confidence)
            if top is None:
                confirmer.reset_presence()

            if event is not None:
                log.info("CONFIRMED %s @ %.2f", event.species, event.confidence)
                logger_client.send(
                    species=event.species,
                    confidence=event.confidence,
                    frame_bgr=frame,
                )

            annotated = draw_dets(frame.copy(), dets, fps)
            streamer.update_frame(annotated)

            if show:
                try:
                    cv2.imshow(win, annotated)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
                except cv2.error as exc:
                    log.warning("Display unavailable, continuing headless: %s", exc)
                    show = False
    except KeyboardInterrupt:
        pass
    finally:
        camera.release()
        if show:
            try:
                cv2.destroyAllWindows()
            except cv2.error:
                pass


if __name__ == "__main__":
    main()