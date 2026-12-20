
import os
from collections import Counter

ROOT = r"D:\YOLO_PCB\dataset\labels"

class_counts = Counter()
total_labels = 0
invalid_lines = []

for split in ["train", "val", "test"]:
    folder = os.path.join(ROOT, split)

    for filename in os.listdir(folder):
        if not filename.endswith(".txt"):
            continue

        path = os.path.join(folder, filename)

        with open(path, "r") as f:
            for line_number, line in enumerate(f, 1):
                parts = line.strip().split()

                if not parts:
                    continue

                try:
                    values = [float(x) for x in parts]

                    if len(values) != 5:
                        raise ValueError("Khong du 5 gia tri")

                    class_id = int(values[0])

                    if values[0] != class_id:
                        raise ValueError("Class ID khong phai so nguyen")

                    if class_id < 0:
                        raise ValueError("Class ID am")

                    if not all(0 <= x <= 1 for x in values[1:]):
                        raise ValueError("Toa do ngoai khoang 0-1")

                    class_counts[class_id] += 1
                    total_labels += 1

                except Exception as e:
                    invalid_lines.append(
                        f"{filename}, dong {line_number}: {e}"
                    )

print("TONG SO DOI TUONG:", total_labels)
print("SO CLASS:", len(class_counts))
print("CLASS ID:", sorted(class_counts.keys()))

print("\nSO DOI TUONG TUNG CLASS:")
for class_id, count in sorted(class_counts.items()):
    print(f"Class {class_id}: {count}")

print("\nSO DONG LOI:", len(invalid_lines))

for error in invalid_lines[:20]:
    print(error)
