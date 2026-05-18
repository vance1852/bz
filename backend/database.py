import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'bilibili.db')


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bvid TEXT NOT NULL,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        quality TEXT NOT NULL,
        file_size INTEGER,
        file_path TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('SELECT COUNT(*) FROM users WHERE username=?', ('admin',))
    if c.fetchone()[0] == 0:
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', ('admin', 'admin123'))
    conn.commit()
    conn.close()


def get_user(username, password):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE username=? AND password=?', (username, password))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def add_history(bvid, title, url, quality, file_size, file_path):
    conn = get_conn()
    c = conn.cursor()
    c.execute('INSERT INTO history (bvid, title, url, quality, file_size, file_path) VALUES (?, ?, ?, ?, ?, ?)',
              (bvid, title, url, quality, file_size, file_path))
    conn.commit()
    hid = c.lastrowid
    conn.close()
    return hid


def list_history():
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM history ORDER BY created_at DESC')
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_history_by_id(hid):
    conn = get_conn()
    c = conn.cursor()
    c.execute('SELECT * FROM history WHERE id=?', (hid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None
