"""Shared detection types. Kept free of torch/ultralytics imports on purpose."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_CLASS_NAMES = {0: "Elephant", 1: "Leopard", 2: "Tiger"}


@dataclass
class Detection:
    species: str
    confidence: float
    bbox_xyxy: list
    class_id: int
