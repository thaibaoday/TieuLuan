# db_mysql.py
import mysql.connector
from mysql.connector import Error
from typing import List, Tuple, Optional

# CẤU HÌNH: chỉnh theo MySQL của bạn
DB_CONFIG = {
    "host": "localhost",
    "user": "face_rec_admin",
    "password": "12345",
    "database": "ai_intrusion"
}

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)

def add_person_to_db(name):
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Kiểm tra nếu tên đã tồn tại (để tránh trùng lặp)
    cursor.execute("SELECT name FROM persons WHERE name = %s", (name,))
    if cursor.fetchone() is not None:
        # Nếu đã tồn tại, không thêm nữa
        cursor.close()
        conn.close()
        return

        # 2. Thêm vào database
    cursor.execute("INSERT INTO persons (name) VALUES (%s)", (name,))
    conn.commit()
    cursor.close()
    conn.close()

def add_user(name: str, folder: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT IGNORE INTO users (name, folder) VALUES (%s, %s)", (name, folder))
    conn.commit()
    cur.close()
    conn.close()

def remove_user(name: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE name=%s", (name,))
    conn.commit()
    cur.close()
    conn.close()

def list_users() -> List[Tuple]:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, folder, created_at FROM users")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

def log_event1(detected_name: Optional[str], status: str, img_path: Optional[str], confidence: Optional[float]):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO logs (detected_name, status, img_path, confidence) VALUES (%s, %s, %s, %s)",
                (detected_name, status, img_path, confidence))
    conn.commit()
    cur.close()
    conn.close()

def get_recent_logs(limit=50):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT timestamp, detected_name, status, img_path, confidence FROM logs ORDER BY id DESC LIMIT %s", (limit,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows

# Sửa class DBManager

class DBManager:
    def __init__(self):
        try:
            # Sử dụng DB_CONFIG đã định nghĩa ở đầu file
            self.conn = mysql.connector.connect(**DB_CONFIG)
            self.cursor = self.conn.cursor()
            print("Database connection established for DBManager.")
        except Error as e:
            print(f"Error connecting to MySQL: {e}")
            self.conn = None
            self.cursor = None

    # Trong db_mysql.py, bên trong class DBManager:

    def log_event(self, name, status, image_path, confidence):
        """Ghi sự kiện nhận diện vào bảng logs."""
        if not self.conn or not self.conn.is_connected():
            print("Lỗi khi ghi log: Kết nối database không hoạt động.")
            return False

        # Đảm bảo thứ tự cột KHỚP với câu lệnh SQL và các tham số truyền vào
        # Thứ tự: detected_name, status, img_path, confidence
        sql = "INSERT INTO logs (detected_name, status, img_path, confidence) VALUES (%s, %s, %s, %s)"
        values = (name, status, image_path, confidence)

        try:
            self.cursor.execute(sql, values)
            self.conn.commit()
            print(f"Log event recorded to 'logs' table: {name} ({status}, Confidence: {confidence:.2f})")
            return True
        except mysql.connector.Error as err:
            print(f"LỖI SQL khi ghi log: {err}")
            return False

    def get_all_logs(self):
        """Lấy toàn bộ lịch sử để hiển thị lên bảng"""
        if not self.conn:
            return []
        try:
            cursor = self.conn.cursor()
            # Lấy 100 dòng mới nhất
            sql = "SELECT id, timestamp, detected_name, status, img_path FROM logs ORDER BY timestamp DESC LIMIT 100"
            cursor.execute(sql)
            return cursor.fetchall()
        except Exception as e:
            print(f"Lỗi lấy lịch sử: {e}")
            return []

    def close(self):

        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
