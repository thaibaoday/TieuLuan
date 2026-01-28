# File: config.py
import os

# Cấu hình Camera
# Lưu ý: %40 là mã hóa của ký tự @
RTSP_URL = "rtsp://admin:%40Thaibao2004@192.168.1.145:554/Streaming/Channels/101"
PTZ_BASE_URL = "http://192.168.1.145/cgi-bin/"

# Cấu hình Database
DB_HOST = "localhost"
DB_USER = "root"
DB_PASS = "" # Điền mật khẩu MySQL của bạn nếu có
DB_NAME = "ai_intrusion"

# Cấu hình AI
THRESHOLD = 0.30