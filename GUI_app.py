import sys
import time
import cv2
import os
import shutil
import requests
import numpy as np
import threading
import smtplib
import queue
import hashlib
import os.path
import socket
import copy

from flask import Flask, Response, request
from gtts import gTTS
import pygame
from email.message import EmailMessage
import imghdr
from requests.auth import HTTPDigestAuth
from PyQt6.QtCore import pyqtSignal, QObject, QThread, QTimer, Qt, QPoint
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QLabel, QPushButton, QWidget, QVBoxLayout,
    QHBoxLayout, QMessageBox, QDialog, QTableWidget, QTableWidgetItem, QHeaderView, QInputDialog
)

import config
from db_mysql import DBManager
from alert_sound import play_alert

# --- CẤU HÌNH TỐI ƯU ---
if os.name == 'nt':
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|buffer_size;1|fflags;nobuffer|flags;low_delay"
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"

# --- GLOBAL VARIABLES ---
global_frame = None
frame_lock = threading.Lock()
flask_app = Flask(__name__)


# --- CÁC HÀM PHỤ TRỢ (PTZ, IP...) ---
def send_ptz_global(direction, action):
    # Thay IP Camera của bạn vào đây nếu khác
    url = "http://192.168.1.145/ISAPI/PTZCtrl/channels/1/continuous"
    speed = 60
    pan, tilt = 0, 0
    if action == "start":
        if direction == "left":
            pan = -speed
        elif direction == "right":
            pan = speed
        elif direction == "up":
            tilt = speed
        elif direction == "down":
            tilt = -speed
    xml = f"""<?xml version="1.0" encoding="UTF-8"?><PTZData><pan>{pan}</pan><tilt>{tilt}</tilt></PTZData>"""
    try:
        requests.put(url, data=xml, headers={'Content-Type': 'application/xml'},
                     auth=HTTPDigestAuth("admin", "@Thaibao2004"), timeout=0.2)
    except:
        pass


def get_ip_address():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0];
        s.close();
        return ip
    except:
        return "127.0.0.1"


# --- FLASK SERVER (MOBILE) ---
def generate_web_frames():
    global global_frame, frame_lock
    last_sent = 0
    while True:
        now = time.time()
        if now - last_sent < 0.05:
            time.sleep(0.01);
            continue
        with frame_lock:
            if global_frame is None: continue
            web_frame = cv2.resize(global_frame, (480, 270))
            _, encoded = cv2.imencode(".jpg", web_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 50])
        last_sent = now
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encoded) + b'\r\n')


@flask_app.route("/")
def index():
    return """
    <html><head><title>Cam Control</title><meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <style>body{background:#111;color:#0f0;text-align:center;font-family:sans-serif;margin:0;user-select:none} img{width:100%;max-width:600px;border-bottom:2px solid #0f0} .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;max-width:300px;margin:20px auto} button{padding:20px;font-size:24px;background:#333;color:#fff;border:none;border-radius:10px} button:active{background:#0f0;color:#000}</style>
    <script>function ptz(d,a){fetch('/ptz/'+d+'/'+a)}</script></head><body><h2>MOBILE CONTROL</h2><img src="/video_feed"><div class="grid"><div></div><button ontouchstart="ptz('up','start')" ontouchend="ptz('up','stop')">▲</button><div></div><button ontouchstart="ptz('left','start')" ontouchend="ptz('left','stop')">◄</button><button>OK</button><button ontouchstart="ptz('right','start')" ontouchend="ptz('right','stop')">►</button><div></div><button ontouchstart="ptz('down','start')" ontouchend="ptz('down','stop')">▼</button><div></div></div></body></html>
    """


@flask_app.route("/video_feed")
def video_feed(): return Response(generate_web_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


@flask_app.route("/ptz/<d>/<a>")
def web_ptz(d, a): threading.Thread(target=send_ptz_global, args=(d, a)).start(); return "OK"


def run_flask(): flask_app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)


# --- CLASS LỊCH SỬ ---
class HistoryWindow(QDialog):
    def __init__(self, db_manager):
        super().__init__()
        self.setWindowTitle("Lịch sử Xâm nhập")
        self.resize(900, 600)
        layout = QVBoxLayout()
        self.table = QTableWidget();
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Thời gian", "Tên", "Trạng thái", "Đường dẫn ảnh"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table);
        self.setLayout(layout)
        self.load_data(db_manager)

    def load_data(self, db_manager):
        data = db_manager.get_all_logs();
        self.table.setRowCount(len(data))
        for row_idx, row_data in enumerate(data):
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(row_data[1])))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(row_data[2])))
            status_item = QTableWidgetItem(str(row_data[3]))
            if row_data[3] in ["Unknown", "Intruder"]:
                status_item.setForeground(Qt.GlobalColor.red)
            else:
                status_item.setForeground(Qt.GlobalColor.green)
            self.table.setItem(row_idx, 2, status_item)
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(row_data[4])))


# --- AI WORKER (CHỈ LO NHẬN DIỆN - KHÔNG LO TRACKING) ---
class AIWorker(QThread):
    # Trả về: (face_image_signature, name, color, dist, status)
    # signature dùng để khớp khuôn mặt với khung hình
    result_ready = pyqtSignal(tuple)

    def __init__(self, db_manager):
        super().__init__()
        self.db_manager = db_manager
        self.running = True
        self.queue = queue.Queue()  # Hàng đợi xử lý
        self.recognizer = None
        self.last_log_time = 0

    def process_face(self, face_img, x, y, w, h):
        """UI ném khuôn mặt vào đây"""
        if self.queue.qsize() < 2:  # Nếu hàng đợi ít việc thì nhận, nhiều thì bỏ qua
            self.queue.put((face_img, x, y, w, h))

    def run(self):
        print("⏳ AI Worker: Đang tải DeepFace...")
        try:
            from recognition_deepface import DeepFaceRecognizer
            self.recognizer = DeepFaceRecognizer()
            print(" AI Worker: DeepFace Sẵn sàng!")
        except Exception as e:
            print(f" Lỗi AI: {e}")

        while self.running:
            try:
                # Lấy mặt ra xử lý (timeout 0.1s)
                item = self.queue.get(timeout=0.1)
                face_img, x, y, w, h = item

                if self.recognizer:
                    # Chạy nhận diện (Nặng)
                    name, dist = self.recognizer.recognize(face_img, threshold=config.THRESHOLD)

                    status = "Unknown";
                    color = (0, 0, 255)
                    if name:
                        status = "Recognized"; color = (0, 255, 0)
                    else:
                        status = "Intruder"

                    # Tạo signature để UI biết đây là kết quả của ô vuông nào
                    # Signature đơn giản là tọa độ x,y (có thể sai lệch xíu nếu mặt di chuyển, nhưng chấp nhận được)
                    self.result_ready.emit((x, y, w, h, name, color, dist, status))

                    # Ghi Log
                    if time.time() - self.last_log_time > 5:
                        if status == "Intruder" or status == "Recognized":
                            self.handle_logging(face_img, name, status, dist)

                self.queue.task_done()
            except queue.Empty:
                pass
            except Exception as e:
                print(f"AI Error: {e}")

    def handle_logging(self, frame, name, status, dist):
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = f"intrusion_images/{ts}_{status}.jpg"
            os.makedirs("intrusion_images", exist_ok=True)
            cv2.imwrite(path, frame)

            log_name = name if name else "Unknown"
            self.db_manager.log_event(log_name, status, path, dist)
            self.last_log_time = time.time()
            if status == "Intruder": threading.Thread(target=self.send_email_thread, args=(path, status)).start()
        except:
            pass

    def send_email_thread(self, path, name):
        try:
            msg = EmailMessage();
            msg['Subject'] = f" CẢNH BÁO: {name}";
            msg['From'] = "phamthaibao57@gmail.com";
            msg['To'] = "phamthaibao57@gmail.com"
            with open(path, 'rb') as f:
                msg.add_attachment(f.read(), maintype='image', subtype='jpg', filename='alert.jpg')
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as s:
                s.login("phamthaibao57@gmail.com", "xnjx miyg fuxx uviz"); s.send_message(msg)
        except:
            pass

    def stop(self):
        self.running = False; self.wait()


# --- CAMERA THREAD ---
class CameraThread(QThread):
    def __init__(self, rtsp_url):
        super().__init__()
        self.rtsp_url = rtsp_url
        self.running = True
        self.latest_frame = None

    def run(self):
        cap = cv2.VideoCapture(self.rtsp_url)
        while self.running:
            if cap.isOpened():
                cap.grab();
                ret, frame = cap.retrieve()
                if ret:
                    self.latest_frame = frame
                else:
                    time.sleep(0.5); cap = cv2.VideoCapture(self.rtsp_url)
            else:
                time.sleep(1); cap = cv2.VideoCapture(self.rtsp_url)
        cap.release()

    def stop(self):
        self.running = False; self.wait()


# --- MAIN APP (TRACKING TRONG NÀY SẼ NHANH) ---
class FaceApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hệ thống AI - Tracking Siêu Tốc")
        self.setGeometry(100, 100, 1100, 750)
        self.db_manager = DBManager()

        # Biến lưu tên người đang nhận diện (Cache)
        # Format: {(x,y,w,h): [Name, Color, Dist, Status, TimeLastUpdated]}
        self.face_cache = {}

        self.speech_queue = queue.Queue()
        self.last_speech_time = 0
        self.last_track_time = 0
        self.is_tracking = False
        os.makedirs("voice_cache", exist_ok=True)

        threading.Thread(target=self.tts_worker, daemon=True).start()
        threading.Thread(target=run_flask, daemon=True).start()

        self.cam_thread = CameraThread(config.RTSP_URL)

        # AI Worker
        self.ai_worker = AIWorker(self.db_manager)
        self.ai_worker.result_ready.connect(self.update_ai_result)
        self.ai_worker.start()

        # Haar Cascade (Load ngay để chạy UI thread)
        p = "haarcascade_frontalface_default.xml"
        if not os.path.exists(p): p = os.path.join("data", p)
        self.face_cascade = cv2.CascadeClassifier(p)

        self.cam_thread.start()
        self.init_ui()

        # Timer hiển thị (30 FPS)
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_screen)
        self.update_timer.start(30)

        # Nhận 1 kết quả từ AI -> Cập nhật vào Cache

    def update_ai_result(self, result):
        x, y, w, h, name, color, dist, status = result
        # Tìm ô vuông gần nhất trong cache để update tên (vì mặt có thể đã di chuyển xíu)
        best_match = None
        min_d = 100

        # Cập nhật thông tin vào cache
        self.face_cache['last_result'] = [name, color, dist, status, time.time()]

        # Xử lý âm thanh
        if time.time() - self.last_speech_time > 10:
            if status == "Recognized":
                self.speak_text(f"Xin chào {name}")
                self.last_speech_time = time.time()
            elif status == "Intruder":
                self.speak_text("Cảnh báo")
                self.last_speech_time = time.time()
                play_alert()

    # Hàm vẽ màn hình (Chạy liên tục 30 FPS)
    # QUAN TRỌNG: Tracking nằm ở đây nên mới nhanh
    def update_screen(self):
        frame = self.cam_thread.latest_frame
        if frame is None: return

        display_frame = cv2.resize(frame, (800, 450))
        gray = cv2.cvtColor(display_frame, cv2.COLOR_BGR2GRAY)

        # 1. Phát hiện mặt nhanh (Haar Cascade) - Ngay trên luồng UI
        # Dùng tham số scaleFactor 1.2, minSize (40,40) để cực nhanh
        faces = self.face_cascade.detectMultiScale(gray, 1.2, 5, minSize=(40, 40))

        current_faces_draw = []

        if len(faces) > 0:
            # Lấy khuôn mặt to nhất để Tracking
            largest_face = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[0]

            # --- LOGIC TRACKING (Xử lý ngay lập tức) ---
            self.auto_track_logic(largest_face)

            for (x, y, w, h) in faces:
                # Mặc định là Unknown đang quét...
                name = "Scanning...";
                color = (0, 255, 255)

                # Kiểm tra xem AI đã trả về kết quả chưa (trong 2 giây gần đây)
                if 'last_result' in self.face_cache:
                    res = self.face_cache['last_result']
                    if time.time() - res[4] < 3.0:  # Nếu kết quả còn mới (< 3s)
                        name, color, _, _ = res[:4]

                # Vẽ
                cv2.rectangle(display_frame, (x, y), (x + w, y + h), color, 2)
                cv2.putText(display_frame, name, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

                # Gửi mặt cho AI (chỉ gửi 1 mặt to nhất hoặc từng mặt, giãn cách thời gian)
                # Chỉ gửi khi AI rảnh (queue size handled in worker)
                # Cắt mặt từ ảnh gốc (tỉ lệ resize là 1 vì detection chạy trên 800x450)
                # Cần map tọa độ về ảnh gốc nếu muốn độ chính xác cao hơn,
                # nhưng ở đây ta gửi ảnh crop từ display_frame cho nhẹ
                face_roi = display_frame[max(0, y):min(450, y + h), max(0, x):min(800, x + w)]
                self.ai_worker.process_face(face_roi, x, y, w, h)

        else:
            # Không thấy mặt -> Xóa cache tên cũ để tránh hiện sai
            if 'last_result' in self.face_cache:
                if time.time() - self.face_cache['last_result'][4] > 2.0:
                    del self.face_cache['last_result']

        # Update Web
        global global_frame, frame_lock
        with frame_lock:
            global_frame = display_frame.copy()

        # Hiển thị lên App
        rgb = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qt_img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        self.label.setPixmap(QPixmap.fromImage(qt_img))

    def auto_track_logic(self, face_box):
        # Tránh gửi lệnh liên tục làm cháy motor
        if time.time() - self.last_track_time < 0.5 or self.is_tracking: return

        x, y, w, h = face_box
        cx = x + w // 2
        # cy = y + h // 2 # Nếu muốn track lên xuống

        screen_center_x = 400  # 800 / 2
        dead_zone = 100  # Vùng an toàn ở giữa, không xoay

        direction = ""
        if cx < screen_center_x - dead_zone:
            direction = "left"
        elif cx > screen_center_x + dead_zone:
            direction = "right"

        if direction:
            self.is_tracking = True
            self.last_track_time = time.time()
            threading.Thread(target=self._run_track, args=(direction,)).start()

    def _run_track(self, direction):
        try:
            send_ptz_global(direction, "start")
            time.sleep(0.2)  # Xoay nhích 1 chút
            send_ptz_global(direction, "stop")
        except:
            pass
        finally:
            self.is_tracking = False

    # --- CÁC HÀM UI KHÁC ---
    def tts_worker(self):
        pygame.mixer.init()
        while True:
            try:
                text = self.speech_queue.get()
                if text is None: break
                filename_hash = hashlib.md5(text.encode()).hexdigest()
                file_path = f"voice_cache/{filename_hash}.mp3"
                if not os.path.exists(file_path): tts = gTTS(text=text, lang='vi'); tts.save(file_path)
                try:
                    pygame.mixer.music.load(file_path);
                    pygame.mixer.music.play()
                    while pygame.mixer.music.get_busy(): time.sleep(0.1)
                    pygame.mixer.music.unload()
                except:
                    pass
                self.speech_queue.task_done()
            except:
                pass

    def speak_text(self, text):
        self.speech_queue.put(text)

    def init_ui(self):
        self.label = QLabel("Đang khởi động Camera...");
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter);
        self.label.setFixedSize(800, 450);
        self.label.setStyleSheet("background:#000;color:#fff;border:2px solid #555")
        layout = QVBoxLayout();
        layout.addWidget(self.label)
        btn_layout = QHBoxLayout()
        self.btn_add = QPushButton(" Thêm Người");
        self.btn_add.clicked.connect(self.add_person)
        self.btn_del = QPushButton(" Xóa Người");
        self.btn_del.clicked.connect(self.delete_person)
        self.btn_his = QPushButton(" Lịch Sử");
        self.btn_his.clicked.connect(self.show_history)
        self.btn_retrain = QPushButton(" Huấn Luyện Lại");
        self.btn_retrain.clicked.connect(self.retrain)
        for b in [self.btn_add, self.btn_del, self.btn_his, self.btn_retrain]: btn_layout.addWidget(b)
        layout.addLayout(btn_layout)
        # PTZ controls
        ptz_row = QHBoxLayout();
        ptz_row.addStretch(1);
        self.btn_left = QPushButton("◄");
        self.btn_right = QPushButton("►");
        self.btn_up = QPushButton("▲");
        self.btn_down = QPushButton("▼")
        self.btn_left.pressed.connect(lambda: self.run_ptz("left", "start"));
        self.btn_left.released.connect(lambda: self.run_ptz("left", "stop"))
        self.btn_right.pressed.connect(lambda: self.run_ptz("right", "start"));
        self.btn_right.released.connect(lambda: self.run_ptz("right", "stop"))
        self.btn_up.pressed.connect(lambda: self.run_ptz("up", "start"));
        self.btn_up.released.connect(lambda: self.run_ptz("up", "stop"))
        self.btn_down.pressed.connect(lambda: self.run_ptz("down", "start"));
        self.btn_down.released.connect(lambda: self.run_ptz("down", "stop"))
        ptz_row.addWidget(self.btn_left);
        v_ptz = QVBoxLayout();
        v_ptz.addWidget(self.btn_up);
        v_ptz.addWidget(self.btn_down);
        ptz_row.addLayout(v_ptz)
        ptz_row.addWidget(self.btn_right);
        ptz_row.addStretch(1);
        layout.addLayout(ptz_row)
        self.setLayout(layout)

    def run_ptz(self, d, a):
        threading.Thread(target=send_ptz_global, args=(d, a)).start()

    def add_person(self):
        if self.cam_thread.latest_frame is None: return
        frame = self.cam_thread.latest_frame.copy()
        name, ok = QInputDialog.getText(self, "Thêm", "Tên:")
        if not ok or not name.strip(): return
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.1, 4)
        if len(faces) == 0: QMessageBox.warning(self, "Lỗi", "Không thấy mặt!"); return
        os.makedirs(f"dataset_faces/{name}", exist_ok=True);
        x, y, w, h = faces[0]
        cv2.imwrite(f"dataset_faces/{name}/{len(os.listdir(f'dataset_faces/{name}')) + 1}.jpg", frame[y:y + h, x:x + w])
        from db_mysql import add_person_to_db;
        add_person_to_db(name)
        QMessageBox.information(self, "OK", f"Đã thêm {name}.")

    def delete_person(self):
        name, ok = QInputDialog.getText(self, "Xóa", "Tên:")
        if ok and os.path.exists(f"dataset_faces/{name}"):
            shutil.rmtree(f"dataset_faces/{name}");
            QMessageBox.information(self, "OK", "Đã xóa!")
            self.retrain()

    def show_history(self):
        HistoryWindow(self.db_manager).exec()

    def retrain(self):
        QMessageBox.information(self, "Info", "Vui lòng khởi động lại App để cập nhật dữ liệu mới.")

    def closeEvent(self, event):
        self.cam_thread.stop();
        self.ai_worker.stop();
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FaceApp()
    window.show()
    sys.exit(app.exec())