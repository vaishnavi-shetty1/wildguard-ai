"""Lean TensorRT detector: no torch, no ultralytics.

Loads a TensorRT engine (built with trtexec from the YOLO ONNX export) and runs
it through ctypes calls into libcudart. Dropping torch saves several hundred MB
of RAM on the 4 GB Jetson Nano, which is what kept the CSI camera alive.
"""

from __future__ import annotations

import ctypes
import logging
import time

import numpy as np

# TensorRT 8.2 python bindings still reference np.bool / np.int / np.float.
for _name, _typ in (("bool", bool), ("int", int), ("float", float)):
    if _name not in np.__dict__:
        setattr(np, _name, _typ)

import cv2
import tensorrt as trt

from detection_types import Detection, DEFAULT_CLASS_NAMES

log = logging.getLogger("wildguard.trt")

_H2D, _D2H = 1, 2


class _CudaRT:
    def __init__(self):
        lib = None
        for name in ("libcudart.so", "libcudart.so.10.2", "/usr/local/cuda/lib64/libcudart.so"):
            try:
                lib = ctypes.CDLL(name)
                break
            except OSError:
                continue
        if lib is None:
            raise OSError("libcudart not found")
        self.lib = lib
        lib.cudaMalloc.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t]
        lib.cudaMemcpy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        lib.cudaFree.argtypes = [ctypes.c_void_p]

    def _check(self, code: int, what: str) -> None:
        if code != 0:
            raise RuntimeError(f"{what} failed with CUDA error {code}")

    def malloc(self, nbytes: int) -> int:
        ptr = ctypes.c_void_p()
        self._check(self.lib.cudaMalloc(ctypes.byref(ptr), nbytes), "cudaMalloc")
        return ptr.value

    def h2d(self, dst: int, src: np.ndarray) -> None:
        self._check(self.lib.cudaMemcpy(dst, src.ctypes.data, src.nbytes, _H2D), "cudaMemcpy H2D")

    def d2h(self, dst: np.ndarray, src: int) -> None:
        self._check(self.lib.cudaMemcpy(dst.ctypes.data, src, dst.nbytes, _D2H), "cudaMemcpy D2H")

    def free(self, ptr: int) -> None:
        self.lib.cudaFree(ptr)


class TrtDetector:
    def __init__(
        self,
        model_path: str,
        imgsz: int = 640,
        conf: float = 0.75,
        iou: float = 0.45,
        species_map: dict | None = None,
        class_names: dict | None = None,
        **_ignored,
    ):
        self.imgsz = imgsz
        self.conf = conf
        self.iou = iou
        self.species_map = species_map or {}
        self.class_names = {int(k): str(v) for k, v in (class_names or DEFAULT_CLASS_NAMES).items()}

        self.cuda = _CudaRT()
        logger = trt.Logger(trt.Logger.WARNING)
        trt.init_libnvinfer_plugins(logger, "")
        with open(model_path, "rb") as f, trt.Runtime(logger) as runtime:
            self.engine = runtime.deserialize_cuda_engine(f.read())
        if self.engine is None:
            raise RuntimeError(f"Could not deserialize TensorRT engine: {model_path}")
        self.context = self.engine.create_execution_context()

        self.bindings: list[int] = []
        self.host_out: np.ndarray | None = None
        self.dev_in = self.dev_out = 0
        self.in_dtype = np.float32
        for i in range(self.engine.num_bindings):
            shape = tuple(self.engine.get_binding_shape(i))
            dtype = trt.nptype(self.engine.get_binding_dtype(i))
            nbytes = int(np.prod(shape)) * np.dtype(dtype).itemsize
            ptr = self.cuda.malloc(nbytes)
            self.bindings.append(ptr)
            if self.engine.binding_is_input(i):
                self.dev_in, self.in_shape, self.in_dtype = ptr, shape, dtype
            else:
                self.dev_out = ptr
                self.host_out = np.empty(shape, dtype=dtype)
        log.info("TensorRT engine loaded: input %s, output %s", self.in_shape, self.host_out.shape)

        t0 = time.perf_counter()
        self.predict(np.zeros((imgsz, imgsz, 3), dtype=np.uint8))
        log.info("TensorRT warm-up done in %.1f s", time.perf_counter() - t0)

    def _to_api_species(self, name: str) -> str | None:
        key = name.strip()
        if key in self.species_map:
            return self.species_map[key]
        low = key.lower()
        return low if low in ("elephant", "tiger", "leopard") else None

    def _letterbox(self, img: np.ndarray):
        h, w = img.shape[:2]
        r = min(self.imgsz / h, self.imgsz / w)
        nh, nw = int(round(h * r)), int(round(w * r))
        top = (self.imgsz - nh) // 2
        left = (self.imgsz - nw) // 2
        canvas = np.full((self.imgsz, self.imgsz, 3), 114, dtype=np.uint8)
        canvas[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        return canvas, r, left, top

    def predict(self, frame_bgr: np.ndarray) -> list:
        img, r, left, top = self._letterbox(frame_bgr)
        x = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None]
        x = np.ascontiguousarray(x, dtype=self.in_dtype) / np.array(255, dtype=self.in_dtype)
        x = np.ascontiguousarray(x)

        self.cuda.h2d(self.dev_in, x)
        if not self.context.execute_v2(self.bindings):
            raise RuntimeError("TensorRT execute_v2 failed")
        self.cuda.d2h(self.host_out, self.dev_out)

        # YOLOv8/11 head: (1, 4 + num_classes, anchors) -> (anchors, 4 + num_classes)
        pred = self.host_out[0].astype(np.float32).T
        scores = pred[:, 4:]
        cls = scores.argmax(axis=1)
        confs = scores[np.arange(len(cls)), cls]
        keep = confs >= self.conf
        if not keep.any():
            return []
        pred, cls, confs = pred[keep], cls[keep], confs[keep]

        cx, cy, bw, bh = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
        x1 = (cx - bw / 2 - left) / r
        y1 = (cy - bh / 2 - top) / r
        x2 = (cx + bw / 2 - left) / r
        y2 = (cy + bh / 2 - top) / r
        fh, fw = frame_bgr.shape[:2]
        x1, x2 = np.clip(x1, 0, fw), np.clip(x2, 0, fw)
        y1, y2 = np.clip(y1, 0, fh), np.clip(y2, 0, fh)

        out: list = []
        for c in np.unique(cls):
            idx = np.where(cls == c)[0]
            boxes = [[float(x1[i]), float(y1[i]), float(x2[i] - x1[i]), float(y2[i] - y1[i])] for i in idx]
            kept = cv2.dnn.NMSBoxes(boxes, confs[idx].astype(float).tolist(), self.conf, self.iou)
            for k in np.array(kept).flatten():
                i = idx[int(k)]
                name = self.class_names.get(int(c), str(int(c)))
                api = self._to_api_species(name)
                if api is None:
                    continue
                out.append(Detection(
                    species=api,
                    confidence=float(confs[i]),
                    bbox_xyxy=[float(x1[i]), float(y1[i]), float(x2[i]), float(y2[i])],
                    class_id=int(c),
                ))
        out.sort(key=lambda d: d.confidence, reverse=True)
        return out

    def close(self) -> None:
        for ptr in self.bindings:
            self.cuda.free(ptr)
        self.bindings = []
