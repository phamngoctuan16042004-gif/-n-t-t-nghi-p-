
import os
import zipfile
import random
from pathlib import Path

ROOT = r"D:\YOLO_PCB"

IMAGE_ZIP = os.path.join(ROOT, "anhgoc.zip")
LABEL_ZIP = os.path.join(
    ROOT,
    "labels_my-project-name_2026-11-07-04-21-51.zip"
)

random.seed(42)

# Doc danh sach anh va nhan
with zipfile.ZipFile(IMAGE_ZIP, "r") as iz, \
     zipfile.ZipFile(LABEL_ZIP, "r") as lz:

    images = {
        Path(f).stem: f
        for f in iz.namelist()
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    }

    labels = {
        Path(f).stem: f
        for f in lz.namelist()
        if f.lower().endswith(".txt")
    }

    # Tim cac file co ten trung nhau
    matched = sorted(set(images) & set(labels))
    missing_labels = sorted(set(images) - set(labels))
    missing_images = sorted(set(labels) - set(images))

    print("ANH:", len(images))
    print("NHAN:", len(labels))
    print("CAP TRUNG KHOP:", len(matched))
    print("ANH THIEU NHAN:", len(missing_labels))
    print("NHAN THIEU ANH:", len(missing_images))

    # Chia du lieu
    random.shuffle(matched)

    n = len(matched)
    n_train = int(n * 0.7)
    n_val = int(n * 0.2)

    splits = {
        "train": matched[:n_train],
        "val": matched[n_train:n_train+n_val],
        "test": matched[n_train+n_val:]
    }

    # Ghi anh va nhan vao dataset
    for split, names in splits.items():
        img_dir = os.path.join(
            ROOT, "dataset", "images", split
        )
        lbl_dir = os.path.join(
            ROOT, "dataset", "labels", split
        )

        os.makedirs(img_dir, exist_ok=True)
        os.makedirs(lbl_dir, exist_ok=True)

        for name in names:
            image_file = images[name]
            label_file = labels[name]

            img_data = iz.read(image_file)
            lbl_data = lz.read(label_file)

            img_ext = Path(image_file).suffix.lower()

            with open(
                os.path.join(img_dir, name + img_ext), "wb"
            ) as f:
                f.write(img_data)

            with open(
                os.path.join(lbl_dir, name + ".txt"), "wb"
            ) as f:
                f.write(lbl_data)

        print(split, ":", len(names), "anh va nhan")

print("\nDA HOAN THANH CHIA DATASET!")
