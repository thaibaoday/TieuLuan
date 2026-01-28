# alert_sound.py
import threading
import os
import time

ALERT_FILE = "alert.mp3"  # nếu bạn muốn dùng mp3, đặt file ở folder project
_COOLDOWN = 5.0  # giãn cách giữa 2 lần play (giây)
_last_play = 0.0

def _play_mp3(path):
    try:
        from playsound import playsound
        playsound(path)
    except Exception as e:
        print("playsound error:", e)

def play_alert():
    global _last_play
    now = time.time()
    if now - _last_play < _COOLDOWN:
        return  # trong thời gian cooldown -> không phát
    _last_play = now

    def sound_thread():
        # ưu tiên dùng winsound (Windows), nhanh và không cần file
        try:
            import winsound
            winsound.Beep(1000, 400)  # tần số 1000Hz trong 400ms
            return
        except Exception:
            pass

        # nếu muốn dùng file mp3, kiểm tra tồn tại rồi phát
        if os.path.exists(ALERT_FILE):
            _play_mp3(ALERT_FILE)
        else:
            # fallback: không có file, in thông báo thay vì ném exception
            print("Alert: (no alert.mp3 found)")

    threading.Thread(target=sound_thread, daemon=True).start()
