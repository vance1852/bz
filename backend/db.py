import sqlite3
import os
import hashlib

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bili.db")


def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS download_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            video_url TEXT NOT NULL,
            bvid TEXT NOT NULL,
            title TEXT NOT NULL,
            cover TEXT DEFAULT '',
            uploader TEXT DEFAULT '',
            duration INTEGER DEFAULT 0,
            quality TEXT NOT NULL,
            quality_desc TEXT DEFAULT '',
            file_size INTEGER DEFAULT 0,
            file_path TEXT DEFAULT '',
            download_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )
    admin_hash = hashlib.sha256("admin123".encode()).hexdigest()
    c.execute("SELECT id FROM users WHERE username = ?", ("admin",))
    if not c.fetchone():
        c.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ("admin", admin_hash),
        )
    conn.commit()
    conn.close()
