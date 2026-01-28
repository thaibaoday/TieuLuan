Hướng dẫn cài đặt
Clone Repository:

Bash
git clone https://github.com/thaibaoday/TieuLuan.git
cd TieuLuan
Tạo môi trường ảo và cài đặt thư viện:

Bash
python -m venv ai_system_env
source ai_system_env/bin/scripts/activate  # Trên Windows: .\ai_system_env\Scripts\activate
pip install -r requirements.txt
Cấu hình hệ thống:

Mở file config.py để cập nhật:

URL RTSP của Camera Tiandy.

Thông tin Database MySQL.

Cấu hình Email (App Password).

Chạy ứng dụng:

Bash
python GUI_app.py
