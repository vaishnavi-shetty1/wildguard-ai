"""POST confirmed detections to WildGuard FastAPI."""

from __future__ import annotations

import base64
import logging
import socket
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlparse

import cv2
import httpx
import numpy as np

logger = logging.getLogger(__name__)

SERVICE_NAME = "WildGuard AI Backend"


def _local_ipv4() -> str | None:
    """IPv4 of the interface that routes to the LAN (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def _is_wildguard(url: str, timeout: float = 1.5) -> bool:
    try:
        r = httpx.get(url.rstrip("/") + "/", timeout=timeout)
        return r.status_code == 200 and r.json().get("service") == SERVICE_NAME
    except Exception:
        return False


def discover_backend(port: int = 8000, hint: str | None = None) -> str | None:
    """Find the WildGuard backend on the local /24 when its DHCP address changed.

    Tries the hinted host first, then every host on this subnet with an open
    port, and keeps only a server whose root endpoint reports the WildGuard
    service name.
    """
    if hint and _is_wildguard(hint):
        return hint.rstrip("/")
    me = _local_ipv4()
    if not me:
        return None
    prefix = me.rsplit(".", 1)[0]
    hosts = [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" != me]

    def port_open(host: str) -> str | None:
        try:
            with socket.create_connection((host, port), timeout=0.4):
                return host
        except OSError:
            return None

    with ThreadPoolExecutor(max_workers=64) as pool:
        candidates = [h for h in pool.map(port_open, hosts) if h]
    for host in candidates:
        url = f"http://{host}:{port}"
        if _is_wildguard(url):
            return url
    return None


class DetectionLogger:
    def __init__(
        self,
        backend_url: str,
        api_key: str,
        device_id: str = "jetson-01",
        timeout_sec: float = 10.0,
        send_thumbnail: bool = True,
        thumbnail_max_side: int = 320,
        thumbnail_jpeg_quality: int = 70,
    ):
        self.base = backend_url.rstrip("/")
        self.port = (urlparse(self.base).port or 8000) if self.base else 8000
        if not self.base or not _is_wildguard(self.base):
            self._rediscover()
        self.headers = {
            "X-Api-Key": api_key,
            "Content-Type": "application/json",
        }
        self.device_id = device_id
        self.timeout = timeout_sec
        self.send_thumbnail = send_thumbnail
        self.thumb_side = thumbnail_max_side
        self.jpeg_q = thumbnail_jpeg_quality

    def _thumb_b64(self, frame_bgr: np.ndarray | None) -> str | None:
        if frame_bgr is None or not self.send_thumbnail:
            return None
        h, w = frame_bgr.shape[:2]
        scale = min(1.0, self.thumb_side / max(h, w))
        if scale < 1.0:
            frame_bgr = cv2.resize(
                frame_bgr,
                (int(w * scale), int(h * scale)),
                interpolation=cv2.INTER_AREA,
            )
        ok, buf = cv2.imencode(
            ".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_q]
        )
        if not ok:
            return None
        return base64.b64encode(buf.tobytes()).decode("ascii")

    def send(
        self,
        species: str,
        confidence: float,
        frame_bgr: np.ndarray | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        gps_fix: bool = False,
    ) -> dict[str, Any] | None:
        payload: dict[str, Any] = {
            "species": species.lower(),
            "confidence": round(float(confidence), 4),
            "gps_fix": bool(gps_fix),
            "device_id": self.device_id,
        }
        if latitude is not None:
            payload["latitude"] = latitude
        if longitude is not None:
            payload["longitude"] = longitude
        thumb = self._thumb_b64(frame_bgr)
        if thumb:
            payload["image_b64"] = thumb

        for attempt in (1, 2):
            url = f"{self.base}/api/v1/detections"
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    r = client.post(url, json=payload, headers=self.headers)
                    r.raise_for_status()
                    data = r.json()
                    logger.info("Posted detection: %s", data)
                    return data
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                logger.warning("Backend %s unreachable (%s)", self.base, exc)
                if attempt == 1 and self._rediscover():
                    continue
                logger.error("Failed to post detection: backend not found")
                return None
            except Exception as exc:
                logger.error("Failed to post detection: %s", exc)
                return None
        return None

    def _rediscover(self) -> bool:
        logger.info("Searching the local network for the WildGuard backend...")
        found = discover_backend(port=self.port, hint=self.base or None)
        if found and found != self.base:
            logger.info("Backend found at %s (was %s)", found, self.base or "unset")
            self.base = found
            return True
        if not found:
            logger.error("No WildGuard backend found on the local network")
        return bool(found) and found == self.base