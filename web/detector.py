
import cv2
import time
import threading
import serial

from pathlib import Path
from ultralytics import YOLO


# ==========================================
# 1. CAU HINH HE THONG
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = (
    BASE_DIR
    / "runs"
    / "PCB_YOLO11_CPU"
    / "weights"
    / "best.pt"
)

CLASS_NAMES = {
    0: "G",
    1: "C",
    2: "D",
    3: "T"
}

CLASS_COLORS = {
    "G": (0, 255, 0),
    "C": (255, 0, 0),
    "D": (0, 165, 255),
    "T": (0, 0, 255)
}

# Camera
CAMERA_INDEX = 0
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720

# YOLO
CONFIDENCE = 0.25
IMAGE_SIZE = 640

# Arduino
COM_PORT = "COM4"
BAUD_RATE = 9600

# Thoi gian phan loai
DECISION_WINDOW_SEC = 1.5

# Thoi gian xac nhan PCB loi
ERROR_CONFIRM_TIME = 1.0

# Thoi gian cho PCB roi khoi camera
REARM_EMPTY_SEC = 1.5


# ==========================================
# 2. LOP NHAN DIEN PCB
# ==========================================

class PCBDetector:

    def __init__(self):

        print("DANG TAI MO HINH YOLO...")

        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"KHONG TIM THAY MO HINH: {MODEL_PATH}"
            )

        self.model = YOLO(str(MODEL_PATH))

        print("DA TAI MO HINH YOLO!")
        print("CLASS CUA MO HINH:", self.model.names)

        self.camera = None
        self.arduino = None

        self.running = False
        self.thread = None

        self.lock = threading.Lock()
        self.latest_frame = None

        self.latest_data = {
            "counts": self.empty_counts(),
            "pcb_type": "CHUA PHAT HIEN",
            "confidence": 0,
            "fps": 0,
            "classes": [],
            "arduino_ready": False,
            "serial_status": "DANG KET NOI"
        }

        # Callback luu database
        self.on_pcb_complete = None

        # Theo doi chu ky PCB
        self.pcb_active = False
        self.pcb_missing_since = None

        self.pcb_max_counts = self.empty_counts()
        self.pcb_max_confidence = 0

        # Theo doi PCB loai 2
        self.error_start_time = None
        self.error_saved = False
        self.error_confirmed = False

        self.error_counts = self.empty_counts()
        self.error_best_frame = None
        self.error_best_confidence = 0

        # Trang thai Arduino
        self.arduino_ready = False

        self.board_started_at = None
        self.board_classes = set()

        self.board_sent = False
        self.last_detection_at = 0

        self.last_result_text = "CHO PCB"

    # ======================================
    # TAO BO DEM
    # ======================================

    def empty_counts(self):

        return {
            "G": 0,
            "C": 0,
            "D": 0,
            "T": 0
        }

    # ======================================
    # PHAN LOAI PCB
    # ======================================

    def classify_pcb(self, counts):

        if (
            counts["C"] > 0
            or counts["D"] > 0
            or counts["T"] > 0
        ):
            return "LOAI 2"

        if counts["G"] > 0:
            return "LOAI 1"

        return "CHUA PHAT HIEN"

    def classify_classes(self, classes):

        if not classes:
            return None

        if classes == {"G"}:
            return "1"

        return "2"

    # ======================================
    # KET NOI ARDUINO
    # ======================================

    def connect_arduino(self):

        try:

            print("DANG KET NOI ARDUINO:", COM_PORT)

            self.arduino = serial.Serial(
                COM_PORT,
                BAUD_RATE,
                timeout=0.01,
                write_timeout=1
            )

            # Cho Arduino reset sau khi mo Serial
            time.sleep(2)

            # Khong xoa bo dem Serial
            # De tranh mat READY_FOR_PCB

            print("DA KET NOI ARDUINO:", COM_PORT)

            with self.lock:
                self.latest_data["serial_status"] = "DA KET NOI"

            return True

        except serial.SerialException as error:

            print("LOI KET NOI ARDUINO:", error)

            with self.lock:
                self.latest_data["serial_status"] = "LOI KET NOI"

            self.arduino = None

            return False

    # ======================================
    # DOC TIN HIEU ARDUINO
    # ======================================

    def read_arduino(self):

        if self.arduino is None:
            return

        if not self.arduino.is_open:
            return

        try:

            while self.arduino.in_waiting:

                line = self.arduino.readline().decode(
                    "utf-8",
                    errors="ignore"
                ).strip()

                if not line:
                    continue

                print("[ARDUINO]", line)

                if "READY_FOR_PCB" in line:

                    self.arduino_ready = True

                    print("[SYSTEM] ARDUINO READY FOR PCB!")

                    with self.lock:

                        self.latest_data["arduino_ready"] = True
                        self.latest_data["serial_status"] = "SAN SANG"

        except serial.SerialException as error:

            print("LOI DOC SERIAL:", error)

            self.arduino_ready = False

            with self.lock:

                self.latest_data["arduino_ready"] = False
                self.latest_data["serial_status"] = "MAT KET NOI"

    # ======================================
    # GUI LENH CHO ARDUINO
    # ======================================

    def send_result(self, code):

        if self.arduino is None:
            print("[ERROR] CHUA KET NOI ARDUINO!")
            return False

        try:

            command = (code + "\n").encode("ascii")

            written = self.arduino.write(command)
            self.arduino.flush()

            if written != len(command):

                print("[ERROR] GUI LENH KHONG DAY DU!")
                return False

            print("[YOLO] DA GUI LENH:", code)

            return True

        except serial.SerialException as error:

            print("[ERROR] LOI GUI SERIAL:", error)

            return False

    # ======================================
    # XU LY LOGIC GUI LENH
    # ======================================

    def update_arduino_control(self, current_classes, now):

        if current_classes:

            self.last_detection_at = now

            if self.arduino_ready and not self.board_sent:

                if self.board_started_at is None:

                    self.board_started_at = now
                    self.board_classes.clear()

                    print("[SYSTEM] BAT DAU PHAN LOAI PCB")

                self.board_classes.update(current_classes)

        # Ket luan PCB sau 1.5 giay

        if (
            self.arduino_ready
            and not self.board_sent
            and self.board_started_at is not None
            and now - self.board_started_at >= DECISION_WINDOW_SEC
        ):

            result_code = self.classify_classes(
                self.board_classes
            )

            if result_code is not None:

                print(
                    "[SYSTEM] CAC CLASS:",
                    sorted(self.board_classes)
                )

                if self.send_result(result_code):

                    self.board_sent = True
                    self.arduino_ready = False

                    if result_code == "1":
                        self.last_result_text = "PCB LOAI 1"
                    else:
                        self.last_result_text = "PCB LOAI 2"

                    print(
                        "[SYSTEM] DA GUI KET QUA CHO ARDUINO"
                    )

                    with self.lock:

                        self.latest_data["arduino_ready"] = False
                        self.latest_data["serial_status"] = "DA GUI LENH"

        # Cho PCB roi khoi camera

        if (
            self.board_sent
            and self.last_detection_at > 0
            and now - self.last_detection_at >= REARM_EMPTY_SEC
        ):

            self.board_sent = False
            self.board_started_at = None
            self.board_classes.clear()
            self.last_detection_at = 0

            print("[SYSTEM] PCB DA ROI CAMERA")

    # ======================================
    # VE KHUNG NHAN DIEN
    # ======================================

    def draw_detections(self, frame, boxes):

        for box in boxes:

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            class_name = CLASS_NAMES.get(
                class_id,
                f"CLASS_{class_id}"
            )

            if class_name not in CLASS_COLORS:
                continue

            x1, y1, x2, y2 = map(
                int,
                box.xyxy[0].tolist()
            )

            color = CLASS_COLORS[class_name]

            label = (
                f"{class_name} "
                f"{confidence * 100:.1f}%"
            )

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                color,
                2
            )

            cv2.putText(
                frame,
                label,
                (x1, max(y1 - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                color,
                2
            )

        return frame

    # ======================================
    # DAT LAI XAC NHAN LOI
    # ======================================

    def reset_error_confirmation(self):

        self.error_start_time = None
        self.error_confirmed = False

        self.error_counts = self.empty_counts()
        self.error_best_frame = None
        self.error_best_confidence = 0

    # ======================================
    # BAT DAU CHU KY PCB
    # ======================================

    def start_pcb_cycle(self):

        self.pcb_active = True
        self.pcb_missing_since = None

        self.pcb_max_counts = self.empty_counts()
        self.pcb_max_confidence = 0

        self.error_saved = False

        self.reset_error_confirmation()

        print("BAT DAU NHAN DIEN PCB MOI")

    # ======================================
    # CAP NHAT DU LIEU PCB
    # ======================================

    def update_pcb_data(self, counts, confidence):

        for name in self.pcb_max_counts:

            self.pcb_max_counts[name] = max(
                self.pcb_max_counts[name],
                counts[name]
            )

        self.pcb_max_confidence = max(
            self.pcb_max_confidence,
            confidence
        )

    # ======================================
    # CAP NHAT DU LIEU LOI
    # ======================================

    def update_error_data(
        self,
        counts,
        confidence,
        frame
    ):

        for name in self.error_counts:

            self.error_counts[name] = max(
                self.error_counts[name],
                counts[name]
            )

        if confidence >= self.error_best_confidence:

            self.error_best_confidence = confidence
            self.error_best_frame = frame.copy()

    # ======================================
    # LUU PCB LOAI 2
    # ======================================

    def save_error_pcb(self):

        if self.error_saved or not self.error_confirmed:
            return

        if self.on_pcb_complete is None:

            print("CHUA CAU HINH HAM LUU DATABASE!")
            return

        final_counts = self.error_counts.copy()

        if self.classify_pcb(final_counts) != "LOAI 2":
            return

        try:

            self.on_pcb_complete(
                final_counts,
                "LOAI 2",
                self.error_best_confidence,
                self.error_best_frame
            )

            self.error_saved = True

            print(
                "DA LUU PCB LOAI 2:",
                final_counts
            )

        except Exception as error:

            print("LOI KHI LUU PCB LOAI 2:", error)

    # ======================================
    # LUU PCB LOAI 1
    # ======================================

    def save_normal_pcb(self):

        if self.on_pcb_complete is None:

            print("CHUA CAU HINH HAM LUU DATABASE!")
            return

        final_counts = self.pcb_max_counts.copy()

        if self.classify_pcb(final_counts) != "LOAI 1":
            return

        try:

            self.on_pcb_complete(
                final_counts,
                "LOAI 1",
                self.pcb_max_confidence,
                None
            )

            print(
                "DA LUU PCB LOAI 1:",
                final_counts
            )

        except Exception as error:

            print("LOI KHI LUU PCB LOAI 1:", error)

    # ======================================
    # KET THUC CHU KY PCB
    # ======================================

    def finish_pcb_cycle(self):

        if not self.pcb_active:
            return

        if self.error_confirmed:

            pcb_type = "LOAI 2"

            if not self.error_saved:
                self.save_error_pcb()

        elif self.pcb_max_counts["G"] > 0:

            pcb_type = "LOAI 1"
            self.save_normal_pcb()

        else:

            pcb_type = "CHUA PHAT HIEN"

        print("KET THUC PCB:", pcb_type)

        self.pcb_active = False
        self.pcb_missing_since = None

        self.error_saved = False
        self.reset_error_confirmation()

        self.pcb_max_counts = self.empty_counts()
        self.pcb_max_confidence = 0

    # ======================================
    # XU LY KHUNG HINH
    # ======================================

    def process_frame(self, frame):

        results = self.model.predict(
            source=frame,
            conf=CONFIDENCE,
            imgsz=IMAGE_SIZE,
            verbose=False
        )

        boxes = results[0].boxes

        counts = self.empty_counts()
        detected_classes = []
        current_classes = set()

        max_confidence = 0

        # Dem linh kien

        for box in boxes:

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            class_name = CLASS_NAMES.get(class_id)

            if class_name not in counts:
                continue

            counts[class_name] += 1
            detected_classes.append(class_name)
            current_classes.add(class_name)

            max_confidence = max(
                max_confidence,
                confidence
            )

        # Chi ve khung YOLO, khong ve bang thong tin

        annotated = self.draw_detections(
            frame.copy(),
            boxes
        )

        detected = sum(counts.values()) > 0
        now = time.time()

        current_type = self.classify_pcb(counts)

        # ==================================
        # CAP NHAT CHU KY PCB
        # ==================================

        if detected:

            if not self.pcb_active:
                self.start_pcb_cycle()

            self.pcb_missing_since = None

            self.update_pcb_data(
                counts,
                max_confidence
            )

            # Xac nhan PCB loi lien tuc

            if current_type == "LOAI 2":

                if self.error_start_time is None:

                    self.error_start_time = now

                    self.error_counts = self.empty_counts()
                    self.error_best_frame = None
                    self.error_best_confidence = 0

                self.update_error_data(
                    counts,
                    max_confidence,
                    annotated
                )

                if (
                    not self.error_saved
                    and now - self.error_start_time
                    >= ERROR_CONFIRM_TIME
                ):

                    self.error_confirmed = True
                    self.save_error_pcb()

            else:

                if not self.error_saved:
                    self.reset_error_confirmation()

        else:

            if self.pcb_active:

                if self.pcb_missing_since is None:

                    self.pcb_missing_since = now

                elif (
                    now - self.pcb_missing_since
                    >= REARM_EMPTY_SEC
                ):

                    self.finish_pcb_cycle()

        # ==================================
        # DIEU KHIEN ARDUINO
        # ==================================

        self.update_arduino_control(
            current_classes,
            now
        )

        # ==================================
        # CAP NHAT DU LIEU WEB
        # ==================================

        display_type = current_type

        if not detected and self.pcb_active:

            if self.error_confirmed:
                display_type = "LOAI 2"
            else:
                display_type = "CHUA PHAT HIEN"

        with self.lock:

            self.latest_data.update({

                "counts": counts.copy(),

                "pcb_type": display_type,

                "confidence": round(
                    max_confidence * 100,
                    1
                ),

                "classes": sorted(
                    set(detected_classes)
                ),

                "arduino_ready": self.arduino_ready

            })

        return annotated

    # ======================================
    # LUONG CAMERA VA YOLO
    # ======================================

    def detection_loop(self):

        print("DANG KHOI DONG CAMERA...")

        # Ket noi Arduino

        if not self.connect_arduino():

            print("KHONG THE KET NOI ARDUINO!")

            self.running = False
            return

        # Mo camera

        self.camera = cv2.VideoCapture(CAMERA_INDEX)

        if not self.camera.isOpened():

            self.camera.release()

            self.camera = cv2.VideoCapture(
                CAMERA_INDEX,
                cv2.CAP_DSHOW
            )

        if not self.camera.isOpened():

            print("KHONG MO DUOC CAMERA!")

            self.camera.release()
            self.camera = None

            self.running = False
            return

        self.camera.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            CAMERA_WIDTH
        )

        self.camera.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            CAMERA_HEIGHT
        )

        print("CAMERA DA SAN SANG!")
        print("YOLO + ARDUINO + WEB DANG HOAT DONG!")

        previous_time = time.time()

        try:

            while self.running:

                # Doc Arduino

                self.read_arduino()

                # Doc camera

                success, frame = self.camera.read()

                if not success:

                    time.sleep(0.05)
                    continue

                current_time = time.time()

                fps = 1 / max(
                    current_time - previous_time,
                    0.001
                )

                previous_time = current_time

                # Xu ly YOLO va Arduino

                annotated = self.process_frame(frame)

                # KHONG GOI draw_system_info()
                # Chi gui hinh YOLO len Web

                with self.lock:

                    self.latest_frame = annotated.copy()

                    self.latest_data["fps"] = round(
                        fps,
                        1
                    )

        except Exception as error:

            print("LOI DETECTOR:", error)

        finally:

            if self.camera is not None:

                self.camera.release()
                self.camera = None

            if self.arduino is not None:

                if self.arduino.is_open:
                    self.arduino.close()

                self.arduino = None

            with self.lock:

                self.latest_data["arduino_ready"] = False
                self.latest_data["serial_status"] = "DA NGAT KET NOI"

            print("DA DUNG CAMERA VA ARDUINO!")

    # ======================================
    # KHOI DONG DETECTOR
    # ======================================

    def start(self):

        if self.running:
            return

        self.running = True

        self.thread = threading.Thread(
            target=self.detection_loop,
            daemon=True
        )

        self.thread.start()

    # ======================================
    # LAY FRAME CAMERA
    # ======================================

    def get_frame(self):

        with self.lock:

            if self.latest_frame is None:
                return None

            return self.latest_frame.copy()

    # ======================================
    # LAY DU LIEU NHAN DIEN
    # ======================================

    def get_data(self):

        with self.lock:

            return {
                "counts": self.latest_data["counts"].copy(),
                "pcb_type": self.latest_data["pcb_type"],
                "confidence": self.latest_data["confidence"],
                "fps": self.latest_data["fps"],
                "classes": self.latest_data["classes"].copy(),
                "arduino_ready": self.latest_data["arduino_ready"],
                "serial_status": self.latest_data["serial_status"]
            }

    # ======================================
    # DUNG DETECTOR
    # ======================================

    def stop(self):

        self.running = False

        if (
            self.thread is not None
            and self.thread.is_alive()
        ):

            self.thread.join(timeout=5)

        if self.camera is not None:

            self.camera.release()
            self.camera = None


# ==========================================
# TAO DOI TUONG DETECTOR
# ==========================================

detector = PCBDetector()
