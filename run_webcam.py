import mimetypes
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")
import argparse
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import partial
from getpass import getpass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import smtplib
import ssl
import threading
import webbrowser

import cv2
import numpy as np
from ultralytics import YOLO

import dahua
import gmail_settings

RECIPIENT = "zerifur@gmail.com"
PKT = timezone(timedelta(hours=5))
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "yolov8n.pt"   # auto-downloads on first run; try yolo11s.pt for more accuracy
CONFIDENCE = 0.25
MAX_PHOTO = 3000000


def send_alert(sender, password, photo, *, recipient=RECIPIENT, camera="Laptop webcam"):
    timestamp = datetime.now(PKT).strftime("%d %b %Y, %I:%M:%S %p PKT")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = f"Unknown person detected - {timestamp}"
    message.set_content(f"{camera} Person deteccted {timestamp}.")
    message.add_attachment(photo, maintype="image", subtype="jpeg", filename="unknown-person.jpg")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20,
                          context=ssl.create_default_context()) as smtp:
        smtp.login(sender, password)
        smtp.send_message(message)


class CameraHandler(SimpleHTTPRequestHandler):
    
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".js": "text/javascript"}

    
    def log_message(self, format, *args):
        # /detect is called several times per second; keep it out of the console
        if getattr(self, "path", "") != "/detect":
            super().log_message(format, *args)

    def do_GET(self):
        if self.path == "/gate-feed":
            if not self.server.camera_command or self.headers.get("X-Camera") != "gate":
                return self.send_error(403)
            return dahua.stream_camera(self, self.server.camera_command)
        if self.path != "/email-enabled":
            return super().do_GET()
        self.send_response(200 if self.server.notify else 204)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if self.headers.get("Origin") != origin:
            return self.send_error(403)
        if self.path == "/detect":
            return self.detect()
        if self.path == "/alert":
            return self.alert()
        return self.send_error(404)

    def read_jpeg(self):
        """Read and validate a JPEG request body. Returns bytes, or None after sending an error."""
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if self.headers.get_content_type() != "image/jpeg" or not 0 < size <= MAX_PHOTO:
            self.send_error(400)
            return None
        photo = self.rfile.read(size)
        if not photo.startswith(b"\xff\xd8\xff") or not photo.endswith(b"\xff\xd9"):
            self.send_error(400)
            return None
        return photo

    def alert(self):
        if not self.server.notify:
            return self.send_error(503)
        photo = self.read_jpeg()
        if photo is None:
            return
        try:
            self.server.notify(photo)
        except smtplib.SMTPAuthenticationError:
            return self.send_error(502, "Check sender Gmail and App Password")
        except (OSError, smtplib.SMTPException):
            return self.send_error(502, "Gmail delivery failed. Check your connection and account")
        self.send_response(204)
        self.end_headers()

    def detect(self):
        photo = self.read_jpeg()
        if photo is None:
            return
        frame = cv2.imdecode(np.frombuffer(photo, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return self.send_error(400)
        try:
            with self.server.yolo_lock:   # ThreadingHTTPServer handles requests in parallel
                result = self.server.yolo.predict(
                    frame, conf=CONFIDENCE, imgsz=640, verbose=False)[0]
        except Exception as error:
            return self.send_error(500, f"YOLO inference failed: {error}")
        detections = []
        for box in result.boxes:
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0])
            detections.append({
                "bbox": [x1, y1, x2 - x1, y2 - y1],   # x, y, width, height (same as COCO-SSD)
                "class": result.names[int(box.cls)],
                "score": float(box.conf),
            })
        body = json.dumps(detections).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dahua", action="store_true", help="Use the gate camera from .env")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--email", action="store_true", help="Use saved Gmail or set it up once")
    options.add_argument("--setup-email", action="store_true", help="Set or replace saved Gmail credentials")
    options.add_argument("--no-email", action="store_true", help="Disable alerts for this run")
    args = parser.parse_args()
    command = None
    recipient = RECIPIENT
    if args.dahua:
        settings = gmail_settings.read_settings()
        try:
            command = dahua.camera_command(settings)
        except (ValueError, ImportError, RuntimeError) as error:
            parser.error(str(error))
        recipient = settings.get("GATE_RECEIVER") or RECIPIENT
    notify = None
    saved = gmail_settings.CONFIG.is_file()
    setup = None if args.no_email else gmail_settings.read_setup()
    if setup or args.setup_email or (args.email and not saved):
        if setup:
            sender, password = setup
        else:
            sender = input(f"Sender Gmail address [Enter for {RECIPIENT}]: ").strip() or RECIPIENT
            password = getpass("Google App Password (hidden): ").replace(" ", "")
        if len(password) != 16 or not password.isascii() or "@" not in sender:
            parser.error("Enter a valid Gmail address and 16-character App Password.")
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20,
                                  context=ssl.create_default_context()) as smtp:
                smtp.login(sender, password)
            gmail_settings.save(sender, password)
            if setup:
                gmail_settings.clear_setup_password()
        except smtplib.SMTPAuthenticationError:
            parser.error("Gmail login failed. Check the sender and App Password.")
        except (OSError, smtplib.SMTPException) as error:
            parser.error(f"Email setup failed: {error}")
        print("Gmail login verified. Encrypted settings saved.")
        saved = True
    if saved and not args.no_email:
        try:
            sender, password = gmail_settings.load()
        except (OSError, ValueError):
            parser.error("Cannot read saved Gmail settings. Run with --setup-email or --no-email.")
        camera = "Dahua gate camera" if command else "Laptop webcam"
        notify = partial(send_alert, sender, password, recipient=recipient, camera=camera)

    print("Loading YOLO11 model...", flush=True)
    try:
        yolo = YOLO(str(MODEL_PATH))
        yolo.predict(np.zeros((640, 640, 3), np.uint8), verbose=False)   # warm-up
    except Exception as error:
        parser.error(f"Cannot load YOLO model: {error}")

    directory = BASE_DIR / "webcam"
    handler = partial(CameraHandler, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server.notify = notify
        server.camera_command = command
        server.yolo = yolo
        server.yolo_lock = threading.Lock()
        url = f"http://127.0.0.1:{server.server_port}/"
        if command:
            url += "?source=dahua"
        print(f"Open {url} for webcam detection. Press Ctrl+C to stop.", flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()