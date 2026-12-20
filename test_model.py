from ultralytics import YOLO

model = YOLO(
    r"D:\YOLO_PCB\runs\PCB_YOLO11_CPU\weights\best.pt"
)

results = model.predict(
    source=r"D:\YOLO_PCB\dataset\images\test",
    conf=0.25,
    save=True
)

print("DA NHAN DIEN XONG!")
