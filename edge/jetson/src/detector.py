"""YOLO inference (.engine / .onnx / .pt via Ultralytics)."""

from __future__ import annotations

import os
from dataclasses import dataclass

# Set environment variable to bypass Ultralytics auto-updating packages on Jetson
os.environ.setdefault("ULTRALYTICS_SKIP_REQUIREMENTS_CHECKS", "1")

import numpy as np

# TensorRT on JetPack requires np.bool, np.int, np.float which were removed in NumPy >= 1.24
if "bool" not in np.__dict__:
    np.bool = bool
if "int" not in np.__dict__:
    np.int = int
if "float" not in np.__dict__:
    np.float = float

from ultralytics import YOLO

DEFAULT_CLASS_NAMES = {0: "Elephant", 1: "Leopard", 2: "Tiger"}


@dataclass
class Detection:
    species: str
    confidence: float
    bbox_xyxy: list
    class_id: int


class WildlifeDetector:
    def __init__(
        self,
        model_path: str,
        imgsz: int = 640,
        conf: float = 0.75,
        iou: float = 0.45,
        device="0",
        species_map: dict | None = None,
        class_names: dict | None = None,
    ):
        # task is required: raw TensorRT engines carry no task metadata
        self.model = YOLO(model_path, task="detect")
        self.imgsz = imgsz
        self.conf = conf
        self.iou = iou
        self.device = device
        self.species_map = species_map or {}
        self.class_names = {int(k): str(v) for k, v in (class_names or DEFAULT_CLASS_NAMES).items()}

    def _to_api_species(self, name: str) -> str | None:
        key = name.strip()
        if key in self.species_map:
            return self.species_map[key]
        low = key.lower()
        if low in ("elephant", "tiger", "leopard"):
            return low
        return None

    def _class_name(self, class_id: int, model_names) -> str:
        # Prefer configured names: engines built with trtexec lose class names.
        if class_id in self.class_names:
            return self.class_names[class_id]
        return str(model_names[class_id])

    def predict(self, frame_bgr: np.ndarray) -> list:
        results = self.model.predict(
            frame_bgr,
            imgsz=self.imgsz,
            conf=self.conf,
            iou=self.iou,
            device=self.device,
            verbose=False,
        )
        out: list = []
        if not results:
            return out
        r0 = results[0]
        if r0.boxes is None or len(r0.boxes) == 0:
            return out

        names = r0.names
        xyxy = r0.boxes.xyxy.cpu().numpy()
        cls = r0.boxes.cls.cpu().numpy().astype(int)
        confs = r0.boxes.conf.cpu().numpy()

        for i in range(len(cls)):
            cid = int(cls[i])
            api_name = self._to_api_species(self._class_name(cid, names))
            if api_name is None:
                continue
            out.append(
                Detection(
                    species=api_name,
                    confidence=float(confs[i]),
                    bbox_xyxy=[float(v) for v in xyxy[i]],
                    class_id=cid,
                )
            )
        out.sort(key=lambda d: d.confidence, reverse=True)
        return out
