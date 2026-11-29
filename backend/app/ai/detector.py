import base64
import os
import threading
import time
from pathlib import Path

import numpy as np
import cv2
from ultralytics import YOLO

from .species_classifier import available as species_model_available
from .species_classifier import classify_crop_bgr

MODEL_DIR = Path(__file__).resolve().parent / "models"
DEFAULT_MODEL_PATH = str(MODEL_DIR / "best.pt")
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_IMGSZ = 640

TARGET_SPECIES = ("elephant", "tiger", "leopard")

# Decision rules chosen on a held-out Open Images eval set (normal photos and
# photos shown on a phone screen); same rules as the Jetson edge postfilter.
# The model runs at a low candidate confidence, the COCO elephant cross-check
# may promote a candidate, then each species needs its own minimum confidence.
CANDIDATE_CONF = 0.10
ELEPHANT_BOOST = 0.90


def _class_thresholds() -> dict:
    """WILDGUARD_CLASS_THRESHOLDS="elephant=0.9,tiger=0.75,leopard=0.8" overrides the defaults."""
    out = {"elephant": 0.90, "tiger": 0.75, "leopard": 0.80}
    raw = (os.getenv("WILDGUARD_CLASS_THRESHOLDS") or "").strip()
    for part in filter(None, (p.strip() for p in raw.split(","))):
        try:
            name, value = part.split("=", 1)
            out[name.strip().lower()] = float(value)
        except ValueError:
            continue
    return out

# The actual class ordering that best.pt was trained with:
# {0: 'Elephant', 1: 'Leopard', 2: 'Tiger'}
# Used to map a species name back to its integer class id when the
# ONNX refiner overrides the YOLO detection (must stay in sync with the
# model's names dict, NOT a hardcoded assumption).
def _species_to_class_id(model_names: dict, species: str) -> int:
    """Return the class id for a species name from the model's names dict."""
    lower = species.strip().lower()
    for idx, name in model_names.items():
        if str(name).strip().lower() == lower:
            return int(idx)
    # Fallback: 0 (unknown mapping)
    return 0

_lock = threading.Lock()
_model = None
_model_path = None

# ---------------------------------------------------------------------------
# Elephant verifier
#
# best.pt sometimes labels elephants as "tiger". The COCO-pretrained
# yolov8n has a very reliable "elephant" class (and no tiger/leopard),
# so it is used as a second opinion: when it sees an elephant overlapping
# a best.pt box, that box is relabelled as elephant. Conversely, a
# best.pt "elephant" with no COCO elephant nearby is left untouched.
# ---------------------------------------------------------------------------
VERIFIER_PATH = MODEL_DIR / "yolov8n.pt"
VERIFIER_CONF = 0.35
VERIFIER_IOU_MATCH = 0.30
_verifier = None
_verifier_failed = False


def _load_verifier():
    global _verifier, _verifier_failed
    if _verifier is not None or _verifier_failed:
        return _verifier
    with _lock:
        if _verifier is None and not _verifier_failed:
            if not VERIFIER_PATH.is_file():
                _verifier_failed = True
                return None
            try:
                _verifier = YOLO(str(VERIFIER_PATH))
            except Exception:
                _verifier_failed = True
    return _verifier


def _iou(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter + 1e-9)


def _coco_elephant_boxes(image_bgr) -> list[tuple[list[float], float]]:
    verifier = _load_verifier()
    if verifier is None:
        return []
    elephant_ids = [k for k, v in verifier.names.items() if v == "elephant"]
    if not elephant_ids:
        return []
    res = verifier.predict(
        image_bgr,
        conf=VERIFIER_CONF,
        classes=elephant_ids,
        imgsz=DEFAULT_IMGSZ,
        verbose=False,
    )
    if not res or res[0].boxes is None or len(res[0].boxes) == 0:
        return []
    boxes = res[0].boxes.xyxy.cpu().numpy().tolist()
    confs = res[0].boxes.conf.cpu().numpy().tolist()
    return list(zip(boxes, confs))


def _resolve_model_path() -> str:
    configured = (os.getenv("WILDLIFE_MODEL_PATH") or "").strip()
    if not configured:
        return DEFAULT_MODEL_PATH
    path = Path(configured).expanduser()
    if path.is_absolute():
        return str(path)
    # A relative WILDLIFE_MODEL_PATH is ambiguous: the server may be started from
    # the repo root (backend.app.main:app) or from backend/ (app.main:app).
    # Resolve against the repo root first, then the current working directory.
    for base in (PROJECT_ROOT, Path.cwd()):
        candidate = base / path
        if candidate.is_file():
            return str(candidate)
    return str(PROJECT_ROOT / path)


def get_model_name() -> str:
    return Path(_resolve_model_path()).name


def _load_model() -> YOLO:
    global _model, _model_path
    path = _resolve_model_path()
    if _model is None or _model_path != path:
        with _lock:
            if _model is None or _model_path != path:
                _model = YOLO(path)
                _model_path = path
    return _model


def get_model_info() -> dict:
    model = _load_model()
    names = model.names

    if isinstance(names, dict):
        classes = [str(names[key]) for key in sorted(names)]
    else:
        classes = [str(name) for name in names]

    normalized = {name.strip().lower() for name in classes}
    missing = [s for s in TARGET_SPECIES if s not in normalized]

    return {
        "model": get_model_name(),
        "path": _resolve_model_path(),
        "imgsz": DEFAULT_IMGSZ,
        "num_classes": len(classes),
        "classes": classes,
        "target_species": list(TARGET_SPECIES),
        "missing_target_species": missing,
        "covers_target_species": not missing,
    }


def decode_image_b64(data: str) -> np.ndarray:
    if not data:
        raise ValueError("Image data is empty")
    encoded = data.strip()
    if encoded.startswith("data:") and "," in encoded:
        encoded = encoded.split(",", 1)[1]
    encoded = encoded.strip() + "=" * (-len(encoded.strip()) % 4)
    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise ValueError(f"Invalid base64 image data: {exc}") from exc
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode image bytes into a valid image")
    return img


def run_detection(
    image_bgr,
    conf: float = 0.40,
    iou: float = 0.45,
    max_detections: int = 20,
    draw: bool = False,
) -> dict:

    model = _load_model()
    names = model.names
    start = time.perf_counter()
    results = model.predict(
        image_bgr,
        conf=min(conf, CANDIDATE_CONF),
        iou=iou,
        imgsz=DEFAULT_IMGSZ,
        verbose=False,
    )
    inference_ms = (time.perf_counter() - start) * 1000.0

    result = results[0] if results else None
    detections: list[dict] = []
    height, width = image_bgr.shape[:2]

    if result is not None and result.boxes is not None and len(result.boxes) > 0:
        xyxy = result.boxes.xyxy.cpu().numpy()
        cls = result.boxes.cls.cpu().numpy().astype(int)
        confs = result.boxes.conf.cpu().numpy()

        refine = species_model_available()
        elephants = _coco_elephant_boxes(image_bgr)
        order = confs.argsort()[::-1][:max_detections]
        for idx in order:
            box = [round(float(v), 1) for v in xyxy[idx]]
            species = str(names[int(cls[idx])]).strip().lower()
            confidence = round(float(confs[idx]), 4)
            class_id = int(cls[idx])

            if refine:
                x1, y1, x2, y2 = map(int, box)
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(width, x2), min(height, y2)
                if x2 > x1 and y2 > y1:
                    refined = classify_crop_bgr(image_bgr[y1:y2, x1:x2])
                    species = refined["species"]
                    confidence = refined["confidence"]
                    # Derive class_id from the model's actual names dict
                    # so the index always matches the checkpoint's class ordering.
                    class_id = _species_to_class_id(names, species)

            # Elephant cross-check: correct best.pt's elephant->tiger/leopard
            # confusion when the COCO model clearly sees an elephant here.
            if elephants:
                best = max(
                    ((_iou(box, eb), ec) for eb, ec in elephants),
                    key=lambda t: t[0],
                )
                if best[0] >= VERIFIER_IOU_MATCH:
                    species = "elephant"
                    confidence = round(max(confidence, ELEPHANT_BOOST, float(best[1])), 4)
                    class_id = _species_to_class_id(names, "elephant")

            detections.append(
                {
                    "class_id": class_id,
                    "species": species,
                    "confidence": confidence,
                    "bbox": box,
                }
            )

    thresholds = _class_thresholds()
    detections = [
        det for det in detections
        if det["confidence"] >= max(conf, thresholds.get(det["species"], 1.01))
    ]

    counts: dict[str, int] = {}
    for detection in detections:
        counts[detection["species"]] = counts.get(detection["species"], 0) + 1

    image_b64 = None
    if draw and result is not None:
        annotated = result.plot()
        ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ok:
            image_b64 = base64.b64encode(buf.tobytes()).decode()

    return {
        "model": get_model_name(),
        "imgsz": DEFAULT_IMGSZ,
        "detections": detections,
        "counts": counts,
        "total": len(detections),
        "inference_ms": round(inference_ms, 2),
        "image_width": width,
        "image_height": height,
        "image_b64": image_b64,
    }

