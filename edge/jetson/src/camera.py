"""CSI camera (IMX219) capture for Jetson via gst-launch + pipe with background reader thread.

Uses 1920x1080 @ 30fps hardware sensor mode scaled to 1280x720 via nvvidconv,
preventing the 120fps CMA buffer overflow on Jetson Nano.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

log = logging.getLogger("wildguard.camera")
LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "camera.log"


class Camera:
    def __init__(self, index: int = 0, width: int = 1280, height: int = 720, fps: int = 15):
        self.index = index
        self.w, self.h = width, height
        self.fps = fps
        self.frame_size = self.w * self.h * 4  # BGRx = 4 bytes per pixel

        self.proc: subprocess.Popen | None = None
        self.f = None
        self._errf = None

        self._lock = threading.Lock()
        self._latest_frame: np.ndarray | None = None
        self._new_frame_event = threading.Event()
        self._running = False
        self._reader_thread: threading.Thread | None = None

        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._start()

    def _start(self) -> bool:
        self._running = True
        self._latest_frame = None
        self._new_frame_event.clear()

        r, w = os.pipe()
        # 1920x1080 @ 30fps is native sensor Mode 2 on IMX219.
        # nvvidconv scales to 1280x720 BGRx with 0 CPU overhead.
        cmd = (
            f"gst-launch-1.0 -e nvarguscamerasrc sensor-id={self.index} ! "
            f"video/x-raw(memory:NVMM),width=1920,height=1080,framerate=30/1,format=NV12 ! "
            f"nvvidconv ! video/x-raw,format=BGRx,width={self.w},height={self.h} ! "
            f"fdsink fd={w} sync=false"
        )
        self._errf = open(LOG_PATH, "wb")
        self.proc = subprocess.Popen(
            cmd.split(),
            stdin=subprocess.DEVNULL,
            pass_fds=(w,),
            stdout=self._errf,
            stderr=subprocess.STDOUT,
        )
        os.close(w)
        self.f = os.fdopen(r, "rb", buffering=0)

        self._reader_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._reader_thread.start()

        log.info("Initializing CSI camera hardware (sensor %d, 1080p@30fps -> %dx%d)...", self.index, self.w, self.h)
        if self._new_frame_event.wait(timeout=15.0):
            log.info("CSI camera ready! Streaming frames.")
            return True
        else:
            self._dump_log()
            log.warning("First frame took longer than 15s; continuing...")
            return False

    def _capture_loop(self) -> None:
        """Background thread: drains the OS pipe with zero-allocation buffers."""
        raw_buf = bytearray(self.frame_size)
        view = memoryview(raw_buf)
        bgr_buf = np.zeros((self.h, self.w, 3), dtype=np.uint8)

        while self._running:
            n_read = 0
            while n_read < self.frame_size and self._running:
                try:
                    chunk = self.f.read(self.frame_size - n_read)
                except Exception:
                    chunk = b""
                if not chunk:
                    if self._running:
                        self._dump_log()
                    return
                view[n_read : n_read + len(chunk)] = chunk
                n_read += len(chunk)

            if not self._running:
                break

            # In-place conversion from raw BGRx buffer to BGR
            arr = np.frombuffer(raw_buf, dtype=np.uint8).reshape(self.h, self.w, 4)
            bgr_buf[:] = arr[:, :, :3]

            with self._lock:
                if self._latest_frame is None:
                    self._latest_frame = bgr_buf.copy()
                else:
                    self._latest_frame[:] = bgr_buf
            self._new_frame_event.set()

    def restart(self) -> None:
        log.info("Restarting camera capture pipeline...")
        self.release()
        time.sleep(2.0)
        self._start()

    def _dump_log(self) -> None:
        try:
            if self._errf:
                self._errf.flush()
            lines = LOG_PATH.read_text(errors="ignore").strip().splitlines()[-25:]
            code = self.proc.poll() if self.proc else None
            log.error("gst-launch exited (code %s). Last output:\n%s", code, "\n".join(lines))
        except Exception:
            pass

    def read(self) -> np.ndarray | None:
        if self.proc and self.proc.poll() is not None:
            self._dump_log()
            return None

        self._new_frame_event.wait(timeout=0.5)
        self._new_frame_event.clear()

        with self._lock:
            if self._latest_frame is not None:
                return self._latest_frame.copy()

        return None

    def release(self) -> None:
        self._running = False
        self._new_frame_event.set()
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        if self.f:
            try:
                self.f.close()
            except Exception:
                pass
        if self._errf:
            try:
                self._errf.close()
            except Exception:
                pass
        if self._reader_thread and self._reader_thread.is_alive():
            self._reader_thread.join(timeout=1.0)
