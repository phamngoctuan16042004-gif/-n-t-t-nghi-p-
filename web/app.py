
from flask import (
    Flask,
    render_template,
    Response,
    jsonify,
    send_from_directory
)

from pathlib import Path
from datetime import datetime
import cv2
import time
import atexit

import database
from detector import detector


# =====================================
# KHOI TAO FLASK
# =====================================

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent

ERROR_DIR = BASE_DIR / "captured_errors"

ERROR_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =====================================
# KHOI TAO DATABASE
# =====================================

database.init_database()


# =====================================
# HAM LUU PCB VAO DATABASE
# =====================================

def save_pcb_to_database(
    class_counts,
    pcb_type,
    confidence,
    image
):

    # Chi chap nhan LOAI 1 va LOAI 2
    if pcb_type not in ["LOAI 1", "LOAI 2"]:
        return

    image_path = None

    # =================================
    # CHI LOAI 2 MOI DUOC LUU ANH
    # =================================

    if pcb_type == "LOAI 2" and image is not None:

        filename = (
            "PCB_ERROR_"
            + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            + ".jpg"
        )

        save_path = ERROR_DIR / filename

        success = cv2.imwrite(
            str(save_path),
            image
        )

        if success:
            image_path = filename
            print("DA LUU ANH PCB LOAI 2:", filename)

        else:
            print("KHONG LUU DUOC ANH PCB!")

    # =================================
    # LUU CA HAI LOAI VAO DATABASE
    # =================================

    database.save_pcb(
        class_counts=class_counts,
        pcb_type=pcb_type,
        confidence=confidence * 100,
        image_path=image_path
    )

    print(
        "DA LUU LICH SU:",
        pcb_type,
        class_counts
    )


# Ket noi ham luu du lieu voi detector
detector.on_pcb_complete = save_pcb_to_database


# =====================================
# TRANG CHU
# =====================================

@app.route("/")
def index():

    return render_template("index.html")


# =====================================
# VIDEO CAMERA
# =====================================

def generate_frames():

    while True:

        frame = detector.get_frame()

        if frame is None:

            time.sleep(0.05)
            continue

        success, buffer = cv2.imencode(
            ".jpg",
            frame
        )

        if not success:
            continue

        frame_bytes = buffer.tobytes()

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + frame_bytes
            + b"\r\n"
        )


@app.route("/video_feed")
def video_feed():

    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


# =====================================
# DU LIEU NHAN DIEN
# =====================================

@app.route("/api/detection")
def api_detection():

    return jsonify(
        detector.get_data()
    )


# =====================================
# THONG KE
# =====================================

@app.route("/api/statistics")
def api_statistics():

    return jsonify(
        database.get_statistics()
    )


# =====================================
# LICH SU
# =====================================

@app.route("/api/history")
def api_history():

    return jsonify(
        database.get_history(100)
    )


# =====================================
# TRANG THAI HE THONG
# =====================================

@app.route("/api/status")
def api_status():

    camera_ready = (
        detector.camera is not None
        and detector.camera.isOpened()
    )

    return jsonify({

        "server": True,

        "camera": camera_ready,

        "model": True

    })


# =====================================
# HIEN THI ANH PCB LOAI 2
# =====================================

@app.route("/captured_errors/<path:filename>")
def captured_error(filename):

    return send_from_directory(
        ERROR_DIR,
        filename
    )


# =====================================
# XOA LICH SU
# =====================================

@app.route("/api/history/delete", methods=["POST"])
def delete_history():

    try:

        image_paths = database.delete_all_history()

        deleted_images = 0

        for filename in image_paths:

            safe_name = Path(filename).name

            if safe_name != filename:
                continue

            image_file = ERROR_DIR / safe_name

            if image_file.is_file():

                image_file.unlink()

                deleted_images += 1

        return jsonify({

            "success": True,

            "message": "DA XOA LICH SU THANH CONG",

            "deleted_images": deleted_images

        })

    except Exception as error:

        print("LOI XOA LICH SU:", error)

        return jsonify({

            "success": False,

            "message": str(error)

        }), 500


# =====================================
# DUNG HE THONG
# =====================================

def shutdown_detector():

    detector.stop()


atexit.register(shutdown_detector)


# =====================================
# CHAY WEB SERVER
# =====================================

if __name__ == "__main__":

    print("=" * 50)
    print("PCB MONITORING SYSTEM")
    print("=" * 50)

    detector.start()

    try:

        app.run(
            host="127.0.0.1",
            port=5000,
            debug=False,
            threaded=True,
            use_reloader=False
        )

    finally:

        detector.stop()
