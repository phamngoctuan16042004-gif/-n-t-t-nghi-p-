
from ultralytics import YOLO
import cv2
import time
import serial
from serial.tools import list_ports

# ==========================================
# 1. CAU HINH YOLO
# ==========================================

MODEL_PATH = r"D:\YOLO_PCB\runs\PCB_YOLO11_CPU\weights\best.pt"

CLASS_NAMES = {
    0: "G",
    1: "C",
    2: "D",
    3: "T"
}

CLASS_COLORS = {
    0: (0, 255, 0),
    1: (0, 165, 255),
    2: (255, 0, 255),
    3: (0, 0, 255)
}

CAMERA_INDEX = 0

# ==========================================
# 2. SERIAL ARDUINO
# ==========================================

COM_PORT = "COM4"
BAUD_RATE = 9600

# ==========================================
# 3. THONG SO NHAN DIEN
# ==========================================

CONFIDENCE = 0.25
IMAGE_SIZE = 640

DECISION_WINDOW_SEC = 1.5
REARM_EMPTY_SEC = 1.5

# ==========================================
# 4. KET NOI ARDUINO
# ==========================================

def show_serial_ports():
    print("\nCAC CONG COM:")
    for port in list_ports.comports():
        print(port.device, "-", port.description)


def connect_arduino():
    try:
        board = serial.Serial(
            COM_PORT,
            BAUD_RATE,
            timeout=0.01,
            write_timeout=1
        )

        # Cho Arduino reset sau khi mo Serial
        time.sleep(2)

        # Khong xoa input buffer de tranh mat READY_FOR_PCB
        print("DA KET NOI ARDUINO:", COM_PORT)

        return board

    except serial.SerialException as error:
        print("LOI KET NOI ARDUINO:", error)
        show_serial_ports()
        raise SystemExit


def read_arduino(board, ready_state):
    while board.in_waiting:
        line = board.readline().decode(
            "utf-8", errors="ignore"
        ).strip()

        if line:
            print("[ARDUINO]", line)

        if "READY_FOR_PCB" in line:
            ready_state = True
            print("[SYSTEM] ARDUINO DA SAN SANG - CO THE NHAN PCB TIEP THEO!")

    return ready_state


def send_result(board, code):
    try:
        command = (code + "\n").encode("ascii")

        written = board.write(command)
        board.flush()

        if written == len(command):
            print("[YOLO] DA GUI LENH:", code)
            return True

        print("[ERROR] GUI LENH KHONG DAY DU!")
        return False

    except serial.SerialException as error:
        print("[ERROR] LOI GUI SERIAL:", error)
        return False


# ==========================================
# 5. PHAN LOAI PCB
# ==========================================

def classify_classes(classes):

    if not classes:
        return None

    if classes == {0}:
        return "1"

    return "2"


# ==========================================
# 6. TAI MODEL
# ==========================================

print("DANG TAI YOLO...")

model = YOLO(MODEL_PATH)

print("DA TAI MODEL!")


# ==========================================
# 7. KET NOI ARDUINO
# ==========================================

arduino = connect_arduino()


# ==========================================
# 8. KET NOI CAMERA
# ==========================================

cap = cv2.VideoCapture(CAMERA_INDEX)

if not cap.isOpened():
    cap.release()
    cap = cv2.VideoCapture(
        CAMERA_INDEX,
        cv2.CAP_DSHOW
    )

if not cap.isOpened():
    print("KHONG MO DUOC WEBCAM!")
    arduino.close()
    raise SystemExit

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

print("WEBCAM DA KET NOI!")
print("NHAN Q DE THOAT.")


# ==========================================
# 9. BIEN TRANG THAI
# ==========================================

prev_time = time.time()

arduino_ready = False

board_started_at = None
board_classes = set()

board_sent = False

last_detection_at = 0

last_result_text = "CHO PCB"

system_status = "DANG CHO ARDUINO"


# ==========================================
# 10. NHAN DIEN REALTIME
# ==========================================

try:

    while True:

        # DOC SERIAL ARDUINO
        arduino_ready = read_arduino(
            arduino,
            arduino_ready
        )

        # DOC CAMERA
        ret, frame = cap.read()

        if not ret:
            print("KHONG DOC DUOC WEBCAM!")
            break

        # YOLO PREDICT
        results = model.predict(
            source=frame,
            imgsz=IMAGE_SIZE,
            conf=CONFIDENCE,
            verbose=False
        )

        result = results[0]

        annotated = frame.copy()

        counts = {i: 0 for i in range(4)}
        current_classes = set()

        # ==================================
        # VE KHUNG NHAN DIEN
        # ==================================

        if result.boxes is not None:

            for box in result.boxes:

                cls = int(box.cls[0])
                conf = float(box.conf[0])

                if cls not in CLASS_NAMES:
                    continue

                counts[cls] += 1
                current_classes.add(cls)

                x1, y1, x2, y2 = map(
                    int,
                    box.xyxy[0].tolist()
                )

                color = CLASS_COLORS[cls]

                cv2.rectangle(
                    annotated,
                    (x1, y1),
                    (x2, y2),
                    color,
                    2
                )

                label = f"{CLASS_NAMES[cls]} {conf:.2f}"

                cv2.putText(
                    annotated,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    color,
                    2
                )

        now = time.time()

        # ==================================
        # THU THAP CLASS PCB
        # ==================================

        if current_classes:

            last_detection_at = now

            if arduino_ready and not board_sent:

                if board_started_at is None:
                    board_started_at = now
                    board_classes.clear()

                    print("[SYSTEM] BAT DAU PHAN LOAI PCB")

                board_classes.update(current_classes)

        # ==================================
        # KET LUAN PCB
        # ==================================

        if (
            arduino_ready
            and not board_sent
            and board_started_at is not None
            and now - board_started_at >= DECISION_WINDOW_SEC
        ):

            result_code = classify_classes(board_classes)

            if result_code is not None:

                print(
                    "[SYSTEM] CAC CLASS:",
                    [CLASS_NAMES[x] for x in board_classes]
                )

                if send_result(arduino, result_code):

                    board_sent = True
                    arduino_ready = False

                    if result_code == "1":
                        last_result_text = "PCB LOAI 1 - CHI CO G"
                    else:
                        last_result_text = "PCB LOAI 2 - LOI"

                    system_status = "DA GUI LENH ARDUINO"

        # ==================================
        # CHO PCB ROI KHOI CAMERA
        # ==================================

        if (
            board_sent
            and last_detection_at > 0
            and now - last_detection_at >= REARM_EMPTY_SEC
        ):

            board_sent = False
            board_started_at = None
            board_classes.clear()
            last_detection_at = 0

            print("[SYSTEM] PCB DA ROI CAMERA")

            system_status = "CHO ARDUINO SAN SANG"

        # ==================================
        # FPS
        # ==================================

        fps = 1 / max(now - prev_time, 0.001)
        prev_time = now

        # ==================================
        # BANG THONG TIN
        # ==================================

        cv2.rectangle(
            annotated,
            (5, 5),
            (430, 340),
            (30, 30, 30),
            -1
        )

        cv2.putText(
            annotated,
            "PCB YOLO11 INSPECTION",
            (15, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2
        )

        y = 75

        for cls in range(4):

            text = f"{CLASS_NAMES[cls]}: {counts[cls]}"

            cv2.putText(
                annotated,
                text,
                (20, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                CLASS_COLORS[cls],
                2
            )

            y += 32

        fps_text = f"FPS: {fps:.1f}"

        cv2.putText(
            annotated,
            fps_text,
            (20, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )

        y += 35

        serial_text = (
            "ARDUINO READY"
            if arduino_ready
            else "ARDUINO BUSY / HOMING"
        )

        cv2.putText(
            annotated,
            serial_text,
            (20, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 255, 0) if arduino_ready else (0, 165, 255),
            2
        )

        cv2.putText(
            annotated,
            last_result_text,
            (15, 285),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            1
        )

        cv2.putText(
            annotated,
            system_status,
            (15, 315),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 0),
            1
        )

        cv2.imshow(
            "PCB REALTIME INSPECTION",
            annotated
        )

        key = cv2.waitKey(1) & 0xFF

        if key in (ord("q"), ord("Q")):
            break


finally:

    cap.release()
    cv2.destroyAllWindows()

    if arduino.is_open:
        arduino.close()

    print("DA DUNG WEBCAM VA SERIAL!")
