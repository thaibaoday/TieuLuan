import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join("events", "intrusion_log.db")

def init_db():
    os.makedirs("events", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS intrusion_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            time TEXT,
            status TEXT
        )
    """)
    conn.commit()
    conn.close()

def log_event(name, status):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO intrusion_log (name, time, status) VALUES (?, ?, ?)",
        (name, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), status)
    )
    conn.commit()
    conn.close()
