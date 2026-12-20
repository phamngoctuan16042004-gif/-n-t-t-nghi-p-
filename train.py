
from ultralytics import YOLO

print("BAT DAU TRAIN YOLO11 BANG CPU")

model = YOLO("yolo11n.pt")

model.train(
    data=r"D:\YOLO_PCB\data.yaml",
    epochs=50,
    imgsz=640,
    batch=4,
    device="cpu",
    workers=0,
    project=r"D:\YOLO_PCB\runs",
    name="PCB_YOLO11_CPU",
    patience=15,
    save=True,
    plots=True,
    cache=False
)

print("DA HOAN THANH TRAIN!")
