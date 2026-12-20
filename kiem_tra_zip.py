
import zipfile
import os

ROOT = r"D:\YOLO_PCB"

zip_files = [
    f for f in os.listdir(ROOT)
    if f.lower().endswith(".zip")
]

if not zip_files:
    print("KHONG TIM THAY FILE ZIP!")
else:
    zip_path = os.path.join(ROOT, zip_files[0])

    with zipfile.ZipFile(zip_path, "r") as z:
        files = z.namelist()

        print("TEN FILE:", zip_files[0])
        print("TONG SO FILE:", len(files))
        print("\nDANH SACH FILE:")

        for f in files[:50]:
            print(f)
