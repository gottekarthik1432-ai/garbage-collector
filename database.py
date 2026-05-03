import sqlite3
import os
import bcrypt
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DATABASE_PATH", "swachhsetu.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id TEXT UNIQUE NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            photo_url TEXT,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK(status IN ('Pending', 'In-Progress', 'Resolved')),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    print("Database tables created.")


def seed_admin():
    conn = get_db()
    cursor = conn.cursor()
    existing = cursor.execute(
        "SELECT id FROM admins WHERE username = ?", ("admin_vce",)
    ).fetchone()
    if not existing:
        hashed = bcrypt.hashpw(
            "Admin@123".encode("utf-8"), bcrypt.gensalt(12)
        )
        cursor.execute(
            "INSERT INTO admins (username, password, role) VALUES (?, ?, ?)",
            ("admin_vce", hashed.decode("utf-8"), "super_admin"),
        )
        conn.commit()
        print("Admin seeded: username=admin_vce | password=Admin@123")
    else:
        print("Admin already exists.")
    conn.close()


def seed_complaints():
    conn = get_db()
    cursor = conn.cursor()
    samples = [
        (
            "RPT-DEMO-001",
            "MG Road, Near City Mall, Bengaluru",
            "Large pile of garbage accumulated near the bus stop. Foul smell affecting commuters.",
            None,
            "Pending",
        ),
        (
            "RPT-DEMO-002",
            "Koramangala 5th Block, Bengaluru",
            "Overflowing dustbin on the main road. Waste spilling onto footpath.",
            None,
            "In-Progress",
        ),
        (
            "RPT-DEMO-003",
            "Indiranagar 100 Feet Road, Bengaluru",
            "Illegal dumping of construction debris on public land.",
            None,
            "Resolved",
        ),
    ]
    for sample in samples:
        cursor.execute(
            """INSERT OR IGNORE INTO complaints
            (report_id, location, description, photo_url, status)
            VALUES (?, ?, ?, ?, ?)""",
            sample,
        )
    conn.commit()
    conn.close()
    print("Sample complaints seeded.")
