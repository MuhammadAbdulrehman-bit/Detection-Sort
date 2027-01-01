# Detection-Sort

A local person-detection security system. A small Python server
(`run_webcam.py`) serves a browser UI and runs YOLO person detection on
frames the browser sends it; the browser draws tracked boxes over a laptop
webcam feed (or an optional Dahua gate camera over RTSP), rings an alarm,
and can email a photo alert via Gmail when a person is detected.

> **Important — face recognition is not wired into the live view.** The repo
> contains face-embedding code (`webcam/faces.mjs`, MediaPipe FaceDetector +
> a FaceNet-style embedder in `webcam/face/`) and a gallery builder
> (`webcam/build_gallery.html`), and the live page even loads the face models
> and `webcam/gallery.json` at startup. But the live labelling code never
> calls it: **every detected person is labelled `PERSON DETECTED`, treated
> as unknown, and triggers the alarm and (if enabled) the email alert —
> including people in the gallery.** There is currently no known/unknown
> distinction in the live system. Wiring `identify()` into `labelPeople()`
> in `webcam/index.html` is future work.

![Webcam detection page (model files not loaded in this capture)](docs/screenshot.svg)

## What works today

- **Person detection (server)** — the browser posts JPEG frames to `/detect`;
  `run_webcam.py` runs YOLOv8n (`yolov8n.pt`, confidence 0.25) via
  Ultralytics/OpenCV and returns bounding boxes.
- **Motion gating + tracking (browser)** — `webcam/motion.js` only keeps
  people who are actually moving (frame differencing) and tracks them across
  frames with IoU + distance matching.
- **Alarm** — `webcam/index.html` plays `webcam/audio/unknown-alarm.mpeg`
  once per newly detected person (after clicking *Enable alarm sound*).
- **Email alerts (optional)** — the browser posts a boxed photo to `/alert`;
  the server sends it via Gmail SMTP with a Pakistan-time timestamp.
  De-duplicated per track for a few seconds in the browser.
- **Gate camera (optional)** — with `--dahua`, `dahua.py` pulls the camera's
  RTSP stream through FFmpeg (via `imageio-ffmpeg`) as an MJPEG pipe and the
  browser (`webcam/gate.js`) keeps only the latest frame.
- **Gallery builder (standalone)** — `webcam/build_gallery.html` builds a
  `gallery.json` of face embeddings from photos, and `temp.py` crops the
  largest person from each photo in `images/` into `known_crops/` using
  YOLO11n. These prepare data for the (not yet wired) recognition step.

## Stack

Python (`ultralytics`, `opencv-python`, `imageio-ffmpeg` — see
`requirements.txt`), vanilla JS in the browser, MediaPipe Tasks Vision
models/WASM vendored under `webcam/face/`. Email credential saving uses
Windows DPAPI, so that path is Windows-only.

## Setup and run

```bash
pip install -r requirements.txt
python run_webcam.py
```

This loads YOLO, starts a local server on a random port, and opens the
detection page in your browser. Click **Start camera** and allow webcam
access.

**Fresh-clone caveat:** the live page fetches `webcam/gallery.json` at
startup and fails to initialise ("Reference gallery unavailable", camera
button stays disabled) if it is missing — and that file is git-ignored, so a
fresh clone does not have it, even though the live view never uses the
gallery. To run from a fresh clone, first create `webcam/gallery.json`
(e.g. build one with `webcam/build_gallery.html`, or save an empty `{}`
JSON object there).

### Email alerts

```bash
python run_webcam.py --email          # use saved Gmail, or set it up once
python run_webcam.py --setup-email    # set/replace saved Gmail credentials
python run_webcam.py --no-email       # disable alerts for this run
```

Credentials come from a `.env` file (`GMAIL_ADDRESS`,
`GMAIL_APP_PASSWORD` — a Gmail **app password**, not the account password)
and are then stored DPAPI-encrypted in `.gmail.dpapi`. The alert recipient
defaults to a hardcoded address (`RECIPIENT` in `run_webcam.py`); change it
before use. For the gate camera, `GATE_RECEIVER` in `.env` overrides it.

### Dahua gate camera

Create `.env` in the project root with `CAMERA_PASSWORD` (required),
`CAMERA_USERNAME`, `CAMERA_IP`, `CAMERA_PORT`, `CAMERA_CHANNEL`,
`CAMERA_SUBTYPE`, and optionally `GATE_RECEIVER`, then:

```bash
python run_webcam.py --dahua
```

## Environment variables (names only)

`GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `GATE_RECEIVER`, `CAMERA_USERNAME`,
`CAMERA_PASSWORD`, `CAMERA_IP`, `CAMERA_PORT`, `CAMERA_CHANNEL`,
`CAMERA_SUBTYPE` — all read from a local `.env` file, never commit it.

## Structure

| Path | Purpose |
| --- | --- |
| `run_webcam.py` | Local server: UI, YOLO `/detect`, `/alert` email, gate feed |
| `dahua.py` | Dahua RTSP → FFmpeg MJPEG frame pipe |
| `gmail_settings.py` | `.env` parsing + DPAPI-encrypted Gmail credentials |
| `temp.py` | Utility: crop largest person from `images/` into `known_crops/` |
| `webcam/index.html` | Live UI: camera, overlay, alarm, email trigger |
| `webcam/detector.js` | Web worker posting frames to `/detect` |
| `webcam/motion.js` | Motion gating + person tracking |
| `webcam/gate.js` | Latest-frame reader for the Dahua feed |
| `webcam/faces.mjs` | Face detection/embedding/identify (**not used live**) |
| `webcam/build_gallery.html` | Standalone gallery builder |
| `webcam/tidy_gallery.py` | One-off gallery merge helper (hardcoded names) |
| `yolov8n.pt`, `yolo11n.pt` | YOLO weights (server detection / crop utility) |

## Limitations / not wired / dead code

- Face recognition is built but **not connected** to the live view (see the
  note at the top). Every person alarms and emails as "unknown".
- Fresh clones fail at startup without `webcam/gallery.json` (git-ignored).
- `webcam/coco.min.js`, `webcam/tf.min.js` and `webcam/model/` are leftover
  TensorFlow.js/COCO-SSD assets from an earlier in-browser detector; nothing
  loads them now.
- `gallery backup.json` (repo root) and `webcam/old_gallery.json` are
  committed face-embedding galleries, and `images/` / `known_crops/` contain
  personal photos. Review/remove before sharing this repo publicly.
- The server binds to localhost only and checks the `Origin` header on
  POSTs; it is a single-user local tool, not a hardened service.
- Detection model/confidence are constants (`MODEL_PATH`, `CONFIDENCE`) in
  `run_webcam.py`; the startup log says "YOLO11" but the loaded model is
  `yolov8n.pt`.
