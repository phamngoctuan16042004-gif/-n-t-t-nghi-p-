
import os

# Thu muc goc du an
ROOT = r"D:\YOLO_PCB"

# Danh sach thu muc can tao
folders = [
    "dataset/images/train",
    "dataset/images/val",
    "dataset/images/test",
    "dataset/labels/train",
    "dataset/labels/val",
    "dataset/labels/test",
    "runs",
    "weights",
]

for folder in folders:
    path = os.path.join(ROOT, folder)
    os.makedirs(path, exist_ok=True)
    print("Da tao:", path)

print("\nHOAN THANH TAO CAY THU MUC YOLO PCB!")
