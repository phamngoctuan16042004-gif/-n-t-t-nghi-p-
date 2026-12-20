
from ultralytics import YOLO
import cv2
import os

# ==============================
# 1. DUONG DAN MO HINH
# ==============================
MODEL_PATH = r"D:\YOLO_PCB\runs\PCB_YOLO11_CPU\weights\best.pt"

# ==============================
# 2. TEN CAC CLASS TAM THOI
# ==============================
CLASS_NAMES = {
    0: "CLASS_0",
    1: "CLASS_1",
    2: "CLASS_2",
    3: "CLASS_3"
}

# ==============================
# 3. CHON NGUON KIEM TRA
# ==============================
# 0 = Webcam
# Hoac thay bang duong dan anh PCB
SOURCE = 0

# Vi du anh:
# SOURCE = r"D:\YOLO_PCB\anh_thu.jpg"

# ==============================
# 4. TAI MO HINH
# ==============================
model = YOLO(MODEL_PATH)

print("DA TAI MO HINH YOLO11!")
print("Nhan Q de thoat camera.")

# ==============================
# 5. NHAN DIEN
# ==============================
results = model.predict(
    source=SOURCE,
    conf=0.25,
    imgsz=640,
    stream=True,
    verbose=False
)

for result in results:

    frame = result.orig_img.copy()

    counts = {}

    if result.boxes is not None:
        for box in result.boxes:

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            name = CLASS_NAMES.get(
                class_id, f"CLASS_{class_id}"
            )

            counts[name] = counts.get(name, 0) + 1

    # Ve khung nhan dien
    annotated = result.plot()

    # Hien thi thong ke
    y = 30

    cv2.putText(
        annotated,
        "PCB YOLO11 INSPECTION",
        (10, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 0),
        2
    )

    y += 35

    for name, count in counts.items():
        cv2.putText(
            annotated,
            f"{name}: {count}",
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2
        )
        y += 30

    cv2.imshow("KIEM TRA PCB THUC TE", annotated)

    # Nhan Q de thoat
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()

print("DA KET THUC KIEM TRA!")
