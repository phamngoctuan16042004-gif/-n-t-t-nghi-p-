
import sqlite3
from pathlib import Path
from datetime import datetime


# =====================================
# DUONG DAN DATABASE
# =====================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "pcb_history.db"


# =====================================
# KET NOI DATABASE
# =====================================

def get_connection():

    conn = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    conn.row_factory = sqlite3.Row

    return conn


# =====================================
# KHOI TAO DATABASE
# =====================================

def init_database():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pcb_history (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            timestamp TEXT NOT NULL,

            class_g INTEGER DEFAULT 0,
            class_c INTEGER DEFAULT 0,
            class_d INTEGER DEFAULT 0,
            class_t INTEGER DEFAULT 0,

            pcb_type TEXT NOT NULL,

            confidence REAL DEFAULT 0,

            image_path TEXT
        )
    """)

    # Kiem tra cot trong database cu
    cursor.execute("""
        PRAGMA table_info(pcb_history)
    """)

    columns = [
        row["name"]
        for row in cursor.fetchall()
    ]

    # Them cot image_path neu chua co
    if "image_path" not in columns:

        cursor.execute("""
            ALTER TABLE pcb_history
            ADD COLUMN image_path TEXT
        """)

    conn.commit()
    conn.close()

    print("DATABASE DA SAN SANG!")


# =====================================
# LUU THONG TIN PCB
# =====================================

def save_pcb(
    class_counts,
    pcb_type,
    confidence=0,
    image_path=None
):

    conn = get_connection()

    try:

        cursor = conn.cursor()

        timestamp = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        cursor.execute("""
            INSERT INTO pcb_history (

                timestamp,

                class_g,
                class_c,
                class_d,
                class_t,

                pcb_type,
                confidence,
                image_path

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            timestamp,

            class_counts.get("G", 0),
            class_counts.get("C", 0),
            class_counts.get("D", 0),
            class_counts.get("T", 0),

            pcb_type,
            confidence,
            image_path

        ))

        conn.commit()

        print("DA LUU PCB VAO DATABASE!")

    finally:

        conn.close()


# =====================================
# LAY LICH SU PCB
# =====================================

def get_history(limit=100):

    conn = get_connection()

    try:

        cursor = conn.cursor()

        cursor.execute("""
            SELECT *
            FROM pcb_history
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# =====================================
# THONG KE PCB
# =====================================

def get_statistics():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        cursor.execute("""
            SELECT

                COUNT(*) AS total,

                SUM(
                    CASE
                        WHEN pcb_type = 'LOAI 1'
                        THEN 1 ELSE 0
                    END
                ) AS type1,

                SUM(
                    CASE
                        WHEN pcb_type = 'LOAI 2'
                        THEN 1 ELSE 0
                    END
                ) AS type2

            FROM pcb_history
        """)

        result = cursor.fetchone()

        cursor.execute("""
            SELECT

                COALESCE(SUM(class_g), 0) AS G,
                COALESCE(SUM(class_c), 0) AS C,
                COALESCE(SUM(class_d), 0) AS D,
                COALESCE(SUM(class_t), 0) AS T

            FROM pcb_history
        """)

        classes = cursor.fetchone()

        return {

            "total": result["total"] or 0,

            "type1": result["type1"] or 0,

            "type2": result["type2"] or 0,

            "classes": dict(classes)

        }

    finally:

        conn.close()


# =====================================
# XOA TOAN BO LICH SU
# =====================================

def delete_all_history():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        # Lay danh sach anh da luu
        cursor.execute("""
            SELECT image_path
            FROM pcb_history
            WHERE image_path IS NOT NULL
        """)

        image_paths = [
            row["image_path"]
            for row in cursor.fetchall()
        ]

        # Xoa toan bo lich su
        cursor.execute("""
            DELETE FROM pcb_history
        """)

        # Reset ID
        cursor.execute("""
            DELETE FROM sqlite_sequence
            WHERE name = 'pcb_history'
        """)

        conn.commit()

        print("DA XOA TOAN BO LICH SU!")

        return image_paths

    finally:

        conn.close()
