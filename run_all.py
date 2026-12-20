
import subprocess
import sys
import time
from pathlib import Path

PROJECT_DIR = Path(r"D:\YOLO_PCB")
ARDUINO_DIR = PROJECT_DIR / "arduino"
WEB_DIR = PROJECT_DIR / "web"
APP_FILE = WEB_DIR / "app.py"

PIO = Path.home() / ".platformio" / "penv" / "Scripts" / "pio.exe"

COM_PORT = "COM4"


def check_files():

    if not PIO.exists():
        raise FileNotFoundError("KHONG TIM THAY PLATFORMIO!")

    if not ARDUINO_DIR.exists():
        raise FileNotFoundError("KHONG TIM THAY THU MUC ARDUINO!")

    if not APP_FILE.exists():
        raise FileNotFoundError("KHONG TIM THAY app.py!")

    if not (ARDUINO_DIR / "platformio.ini").exists():
        raise FileNotFoundError("KHONG TIM THAY platformio.ini!")

    if not (ARDUINO_DIR / "src" / "main.cpp").exists():
        raise FileNotFoundError("KHONG TIM THAY main.cpp!")


def run_command(command, description):

    print("\n" + "=" * 50)
    print(description)
    print("=" * 50)

    result = subprocess.run(
        command,
        cwd=str(PROJECT_DIR)
    )

    if result.returncode != 0:
        raise RuntimeError(description + " THAT BAI!")

    print("\nHOAN THANH:", description)


def main():

    print("=" * 50)
    print("PCB ROBOT + WEB MONITORING SYSTEM")
    print("=" * 50)

    check_files()

    print("\nCONG NAP ARDUINO:", COM_PORT)

    # 1. BIEN DICH ARDUINO
    run_command(
        [
            str(PIO),
            "run",
            "-d",
            str(ARDUINO_DIR)
        ],
        "1. BIEN DICH ARDUINO"
    )

    # 2. NAP ARDUINO
    run_command(
        [
            str(PIO),
            "run",
            "-d",
            str(ARDUINO_DIR),
            "-t",
            "upload",
            "--upload-port",
            COM_PORT
        ],
        "2. NAP CODE ARDUINO"
    )

    print("\nARDUINO DA NAP CODE THANH CONG!")

    time.sleep(2)

    # 3. KHOI DONG WEB
    print("\n3. KHOI DONG YOLO + ARDUINO + WEB SERVER")

    print("\nMO TRINH DUYET TAI:")
    print("http://127.0.0.1:5000")

    subprocess.run(
        [
            sys.executable,
            str(APP_FILE)
        ],
        cwd=str(WEB_DIR)
    )

    print("\nDA DUNG HE THONG PCB!")


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nNGUOI DUNG DA DUNG HE THONG!")

    except Exception as error:
        print("\nLOI:", error)

    finally:
        print("\nKET THUC RUN_ALL!")

import subprocess
import sys
import time
import webbrowser
from pathlib import Path

# ==========================================
# 1. CAU HINH DUONG DAN
# ==========================================

PROJECT_DIR = Path(r"D:\YOLO_PCB")

ARDUINO_DIR = PROJECT_DIR / "arduino"

WEB_DIR = PROJECT_DIR / "web"

APP_FILE = WEB_DIR / "app.py"

PIO = (
    Path.home()
    / ".platformio"
    / "penv"
    / "Scripts"
    / "pio.exe"
)

COM_PORT = "COM4"

WEB_URL = "http://127.0.0.1:5000"


# ==========================================
# 2. KIEM TRA FILE
# ==========================================

def check_files():

    required_files = [
        PIO,
        ARDUINO_DIR / "platformio.ini",
        ARDUINO_DIR / "src" / "main.cpp",
        APP_FILE,
        WEB_DIR / "detector.py",
        WEB_DIR / "database.py",
        WEB_DIR / "templates" / "index.html"
    ]

    for file in required_files:

        if not file.exists():

            raise FileNotFoundError(
                f"KHONG TIM THAY FILE: {file}"
            )

    print("DA KIEM TRA FILE THANH CONG!")


# ==========================================
# 3. CHAY LENH
# ==========================================

def run_command(command, description):

    print("\n" + "=" * 50)
    print(description)
    print("=" * 50)

    result = subprocess.run(
        command,
        cwd=str(PROJECT_DIR)
    )

    if result.returncode != 0:

        raise RuntimeError(
            description + " THAT BAI!"
        )

    print("HOAN THANH:", description)


# ==========================================
# 4. CHUONG TRINH CHINH
# ==========================================

def main():

    print("=" * 50)
    print("PCB ROBOT + YOLO + WEB SERVER")
    print("=" * 50)

    check_files()

    # 1. BIEN DICH ARDUINO

    run_command(
        [
            str(PIO),
            "run",
            "-d",
            str(ARDUINO_DIR)
        ],
        "1. BIEN DICH ARDUINO"
    )

    # 2. NAP ARDUINO

    run_command(
        [
            str(PIO),
            "run",
            "-d",
            str(ARDUINO_DIR),
            "-t",
            "upload",
            "--upload-port",
            COM_PORT
        ],
        "2. NAP CODE ARDUINO"
    )

    print("\nARDUINO DA NAP CODE THANH CONG!")

    time.sleep(2)

    # 3. KHOI DONG WEB SERVER

    print("\n" + "=" * 50)
    print("3. KHOI DONG YOLO + ARDUINO + WEB")
    print("=" * 50)

    print("\nDIA CHI WEB:")
    print(WEB_URL)

    print("\nDANG KHOI DONG APP.PY...")

    # Mo trinh duyet sau khi Flask co thoi gian khoi dong
    webbrowser.open(WEB_URL)

    # Chi chay app.py, khong chay webcam_pcb.py
    subprocess.run(
        [
            sys.executable,
            str(APP_FILE)
        ],
        cwd=str(WEB_DIR)
    )

    print("\nDA DUNG HE THONG PCB!")


# ==========================================
# 5. CHAY
# ==========================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print("\nNGUOI DUNG DA DUNG HE THONG!")

    except Exception as error:

        print("\nLOI:", error)

    finally:

        print("\nKET THUC RUN_ALL!")
