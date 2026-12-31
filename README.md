# Detection-Sort

A local person-detection and face-recognition security system. It watches a laptop webcam or a Dahua gate camera (RTSP), detects people with YOLO, recognises known faces against a locally built gallery, and sends a Gmail alert with a photo when an **unknown** person is detected.

Everything runs locally: a small Python server serves the browser UI and runs YOLO inference, while face detection/embedding runs in the browser with MediaPipe Tasks Vision.

## How it works

1. **Person detection (server)** — `run_webcam.py` serves the UI from `webcam/` and exposes a `/detect` endpoint. The browser sends JPEG frames to it; the server runs YOLOv8n (`yolov8n.pt`, confidence 0.25) via Ultralytics/OpenCV and returns bounding boxes.
2. **Tracking (browser)** — `webcam/motion.js` tracks detected people across frames using box overlap (IoU) and distance, so a fast walker is still matched to the same track.
3. **Face recognition (browser)** — `webcam/faces.mjs` uses MediaPipe FaceDetector + a FaceNet-style ImageEmbedder (`webcam/face/`) to produce a face descriptor, which is compared against the known-face gallery (`webcam/gallery.json`, built with `webcam/build_gallery.html`).
4. **Unknown-person alert** — if a detected person is not recognised, the browser posts a photo to `/alert` and the server emails it via Gmail SMTP (`gmail_settings.py`), with the camera name and a Pakistan-time timestamp.
5. **Gate camera (optional)** — with `--dahua`, `dahua.py` pulls the Dahua camera's RTSP stream through FFmpeg (via `imageio-ffmpeg`), converts it to an MJPEG frame pipe, and serves the latest frame to the browser. Only the newest frame is kept, so a slow laptop never replays old footage.

## Setup

```bash
pip install -r requirements.txt
python run_webcam.py
```

This opens the detection page in your browser (`http://127.0.0.1:<port>/`). Click **Start camera** and allow webcam access.

### Email alerts

```bash
python run_webcam.py --email          # use saved Gmail, or set it up once
python run_webcam.py --setup-email    # set/replace saved Gmail credentials
python run_webcam.py --no-email       # disable alerts for this run
```

Gmail credentials can also be supplied through a `.env` file (`GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` — use a Gmail **app password**, not your account password). Saved credentials are stored encrypted with Windows DPAPI in `.gmail.dpapi`. Both `.env` and `.gmail.dpapi*` are git-ignored — never commit them.

### Dahua gate camera

Create a `.env` file in the project root:

```ini
CAMERA_PASSWORD=your-camera-password
CAMERA_USERNAME=admin
CAMERA_IP=192.168.1.108
CAMERA_PORT=554
CAMERA_CHANNEL=1
CAMERA_SUBTYPE=1
GATE_RECEIVER=alerts@example.com
```

Then run:

```bash
python run_webcam.py --dahua
```

## Building the known-face gallery

Open `webcam/build_gallery.html` through the running server, enter a person's name, choose several clear photos of them, and build/download the updated `gallery.json` into `webcam/`. `webcam/tidy_gallery.py` is a small helper for merging/renaming gallery entries.

`temp.py` is a standalone utility that runs YOLO11n (`yolo11n.pt`) over the photos in `images/` and saves the largest detected person from each photo as a crop in `known_crops/` — useful for preparing reference images.

## Project structure

| Path | Purpose |
| --- | --- |
| `run_webcam.py` | Local server: serves the UI, YOLO `/detect` endpoint, `/alert` email endpoint, gate-feed streaming |
| `dahua.py` | Dahua RTSP → FFmpeg MJPEG frame pipe for the gate camera |
| `gmail_settings.py` | Gmail credential storage (`.env` / Windows DPAPI) |
| `temp.py` | Utility: crop the largest person from each photo in `images/` into `known_crops/` |
| `webcam/index.html` | Browser UI: camera view, detection overlay, alarm sound |
| `webcam/detector.js` | Web worker that posts frames to the server's `/detect` endpoint |
| `webcam/motion.js` | Person tracking across frames (IoU + distance matching) |
| `webcam/faces.mjs` | Face detection and embedding (MediaPipe Tasks Vision) |
| `webcam/gate.js` | Reads the Dahua MJPEG gate feed, keeping only the latest frame |
| `webcam/build_gallery.html` | Tool to build the known-face gallery from photos |
| `webcam/face/`, `webcam/model/`, `webcam/audio/` | Face models/WASM, detection model assets, alarm sound |
| `images/`, `known_crops/` | Reference photos and extracted person crops |
| `yolov8n.pt`, `yolo11n.pt` | YOLO model weights (server detection / crop utility) |
| `requirements.txt` | Python dependencies: `ultralytics`, `opencv-python`, `imageio-ffmpeg` |

## Notes

- The alert recipient is set by `RECIPIENT` in `run_webcam.py` (or `GATE_RECEIVER` in `.env` for the gate camera).
- Detection model and confidence are set by `MODEL_PATH` / `CONFIDENCE` in `run_webcam.py`.
- Reference photos, face crops, and gallery data are personal data — review what you commit to a public repository.
