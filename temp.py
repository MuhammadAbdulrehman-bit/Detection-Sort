from ultralytics import YOLO
import cv2, os, numpy as np

model = YOLO("yolo11n.pt")
os.makedirs("known_crops", exist_ok=True)

files = os.listdir("images")
print("Files found in image folder:", len(files))

saved = 0
for i, name in enumerate(files):
    path = os.path.join("images", name)
    # safe way to open (works with special characters in the name)
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        print("Could not open:", name)
        continue

    result = model(img, classes=[0], verbose=False)[0]  # 0 = person
    if len(result.boxes) == 0:
        print("No person found:", name)
        continue

    # take the biggest person in the picture
    box = max(result.boxes, key=lambda b: (b.xyxy[0][2]-b.xyxy[0][0]) * (b.xyxy[0][3]-b.xyxy[0][1]))
    x1, y1, x2, y2 = map(int, box.xyxy[0])
    cv2.imwrite(f"known_crops/person_{i:03d}.jpg", img[y1:y2, x1:x2])
    saved += 1

print("Saved crops:", saved)