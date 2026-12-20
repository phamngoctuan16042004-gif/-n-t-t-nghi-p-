
import os
import cv2
import random
from pathlib import Path
from collections import defaultdict

ROOT = r"D:\YOLO_PCB\dataset"
OUTPUT = r"D:\YOLO_PCB\kiem_tra_class"

os.makedirs(OUTPUT, exist_ok=True)
random.seed(42)

samples = defaultdict(list)

# Tim mau cua tung class
for split in ["train", "val"]:
    img_dir = os.path.join(ROOT, "images", split)
    lbl_dir = os.path.join(ROOT, "labels", split)

    for filename in os.listdir(lbl_dir):
        if not filename.endswith(".txt"):
            continue

        label_path = os.path.join(lbl_dir, filename)
        image_path = None

        for ext in [".jpg", ".jpeg", ".png"]:
            candidate = os.path.join(
                img_dir, Path(filename).stem + ext
            )
            if os.path.exists(candidate):
                image_path = candidate
                break

        if image_path is None:
            continue

        with open(label_path, "r") as f:
            lines = f.readlines()

        for line in lines:
            p = line.split()
            if len(p) != 5:
                continue

            cls = int(float(p[0]))
            samples[cls].append((image_path, p))

# Tao anh crop cho tung class
for cls in sorted(samples):
    folder = os.path.join(OUTPUT, f"class_{cls}")
    os.makedirs(folder, exist_ok=True)

    chosen = random.sample(
        samples[cls],
        min(20, len(samples[cls]))
    )

    for i, (image_path, p) in enumerate(chosen):
        img = cv2.imread(image_path)

        if img is None:
            continue

        h, w = img.shape[:2]

        x, y, bw, bh = map(float, p[1:])

        x1 = int((x - bw / 2) * w)
        y1 = int((y - bh / 2) * h)
        x2 = int((x + bw / 2) * w)
        y2 = int((y + bh / 2) * h)

        # Gioi han toa do trong anh
        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(w, x2)
        y2 = min(h, y2)

        # Crop co them vung xung quanh
        margin = 30
        x1 = max(0, x1 - margin)
        y1 = max(0, y1 - margin)
        x2 = min(w, x2 + margin)
        y2 = min(h, y2 + margin)

        crop = img[y1:y2, x1:x2]

        if crop.size == 0:
            continue

        output_path = os.path.join(
            folder, f"sample_{i+1}.jpg"
        )

        cv2.imwrite(output_path, crop)

    print(
        f"Class {cls}: {len(chosen)} mau -> {folder}"
    )

print("\nDA TAO ANH KIEM TRA CLASS!")
