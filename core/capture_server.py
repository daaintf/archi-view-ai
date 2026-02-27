# -*- coding: utf-8 -*-
"""
캡처 수신 서버
Streamlit 내부에서 백그라운드로 실행되며
V-World 3D 지도의 canvas 캡처를 HTTP로 수신
"""

import threading
import base64
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

CAPTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "captures")
os.makedirs(CAPTURE_DIR, exist_ok=True)

_server_instance = None
_server_thread = None


class CaptureHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # 로그 출력 억제

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))

            img_b64 = data.get("image", "")
            label = data.get("label", "scene")

            if img_b64.startswith("data:image"):
                img_b64 = img_b64.split(",", 1)[1]

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{label}_{timestamp}.jpg"
            filepath = os.path.join(CAPTURE_DIR, filename)

            with open(filepath, "wb") as f:
                f.write(base64.b64decode(img_b64))

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "file": filename}).encode())

        except Exception as e:
            self.send_response(500)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(str(e).encode())


def start_server(port=8599):
    global _server_instance, _server_thread
    if _server_thread and _server_thread.is_alive():
        return

    _server_instance = HTTPServer(("localhost", port), CaptureHandler)

    def run():
        _server_instance.serve_forever()

    _server_thread = threading.Thread(target=run, daemon=True)
    _server_thread.start()
    print(f"[캡처서버] 시작 완료 - port {port}")


def get_captures():
    """captures 폴더의 이미지 목록 반환 (최신순)"""
    files = []
    for f in os.listdir(CAPTURE_DIR):
        if f.lower().endswith((".jpg", ".jpeg", ".png")):
            full_path = os.path.join(CAPTURE_DIR, f)
            files.append({
                "name": f,
                "path": full_path,
                "mtime": os.path.getmtime(full_path),
            })
    return sorted(files, key=lambda x: x["mtime"], reverse=True)
