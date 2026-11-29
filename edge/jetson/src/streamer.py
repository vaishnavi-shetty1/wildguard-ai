"""Lightweight MJPEG server for streaming live detection frames to the monitor."""

from __future__ import annotations

import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import cv2

log = logging.getLogger("wildguard.streamer")


class MJPEGServer:
    def __init__(self, host: str = "0.0.0.0", port: int = 8088):
        self.host = host
        self.port = port
        self.latest_jpeg: bytes | None = None
        self.lock = threading.Lock()
        self.server: HTTPServer | None = None
        self.thread: threading.Thread | None = None
        self._start()

    def update_frame(self, frame_bgr) -> None:
        if frame_bgr is None:
            return
        ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
        if ok:
            with self.lock:
                self.latest_jpeg = buf.tobytes()

    def _start(self) -> None:
        server_self = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass  # suppress HTTP request console spam

            def do_GET(self):
                if self.path in ("/", "/index.html"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    html = """<!DOCTYPE html>
<html>
<head>
    <title>WildGuard Live Monitor</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { margin: 0; background: #0b0f19; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; font-family: 'Segoe UI', Tahoma, sans-serif; color: #fff; overflow: hidden; }
        .header { margin-bottom: 12px; display: flex; align-items: center; gap: 12px; }
        .badge { background: #10b981; color: #000; font-weight: bold; padding: 4px 10px; border-radius: 12px; font-size: 13px; text-transform: uppercase; }
        h1 { margin: 0; font-size: 22px; color: #f3f4f6; letter-spacing: 0.5px; }
        .stream-container { position: relative; max-width: 95vw; max-height: 85vh; border: 2px solid #10b981; border-radius: 10px; overflow: hidden; box-shadow: 0 0 25px rgba(16,185,129,0.25); background: #000; }
        img { display: block; max-width: 95vw; max-height: 85vh; width: auto; height: auto; object-fit: contain; }
    </style>
</head>
<body>
    <div class="header">
        <span class="badge">&#9679; LIVE</span>
        <h1>WildGuard AI - Animal Detection Monitor</h1>
    </div>
    <div class="stream-container">
        <img src="/stream" alt="Live Camera Stream">
    </div>
</body>
</html>"""
                    self.wfile.write(html.encode("utf-8"))
                    return

                if self.path == "/stream":
                    self.send_response(200)
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Expires", "0")
                    self.end_headers()
                    while True:
                        with server_self.lock:
                            jpeg = server_self.latest_jpeg
                        if jpeg:
                            try:
                                self.wfile.write(b"--frame\r\n")
                                self.wfile.write(b"Content-Type: image/jpeg\r\n")
                                self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii"))
                                self.wfile.write(jpeg)
                                self.wfile.write(b"\r\n")
                            except (BrokenPipeError, ConnectionResetError):
                                break
                        threading.Event().wait(0.04)

        try:
            self.server = HTTPServer((self.host, self.port), Handler)
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
            log.info("Live monitor stream started at http://%s:%d", self.host, self.port)
        except Exception as e:
            log.error("Failed to start MJPEG streamer: %s", e)
