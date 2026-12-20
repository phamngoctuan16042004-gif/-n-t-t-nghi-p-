import cv2
import time

print("BAT DAU KIEM TRA CAMERA...")

for i in range(10):
    print(f"\nDang kiem tra camera index {i}...")

    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)

    if not cap.isOpened():
        print(f"Camera {i}: KHONG MO DUOC")
        cap.release()
        continue

    ret, frame = cap.read()

    if ret:
        print(f"CAMERA {i}: HOAT DONG")

        cv2.imshow(f"CAMERA INDEX {i}", frame)

        print("Dang hien thi 3 giay...")
        cv2.waitKey(3000)

        cv2.destroyAllWindows()
    else:
        print(f"Camera {i}: KHONG DOC DUOC HINH")

    cap.release()

print("\nDA KIEM TRA XONG!")