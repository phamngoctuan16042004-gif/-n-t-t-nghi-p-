import os
import zipfile
from collections import Counter

ROOT = r"D:\YOLO_PCB"

for name in os.listdir(ROOT):
    if name.lower().endswith(".zip"):
        path = os.path.join(ROOT, name)

        print("\n==========", name, "==========")

        with zipfile.ZipFile(path, "r") as z:
            files = [f for f in z.namelist() if not f.endswith("/")]

            ext = Counter(
                os.path.splitext(f)[1].lower()
                for f in files
            )

            print("Tong so file:", len(files))
            print("Dinh dang:", dict(ext))

            for f in files[:10]:
                print(f)