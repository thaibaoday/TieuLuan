# main_deepface_mysql.py
import cv2, time, threading, os
from recognition_deepface import DeepFaceRecognizer
from db_mysql import log_event
from detection import detect_faces    # bạn dùng haarcascade detect_faces (hoặc YOLO wrapper)
from alert_sound import play_alert   # hàm play_alert() dùng playsound
from camera_config import CAPTURE_SOURCE

EVENTS_DIR = "events"
os.makedirs(EVENTS_DIR, exist_ok=True)

def save_event_img(img):
    ts = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(EVENTS_DIR, f"event_{ts}.jpg")
    cv2.imwrite(path, img)
    return path

def main_loop():
    recognizer = DeepFaceRecognizer(db_path="dataset_faces", model_name="Facenet")
    cap = cv2.VideoCapture(CAPTURE_SOURCE)
    if not cap.isOpened():
        print("Không mở được camera. Kiểm tra CAPTURE_SOURCE trong camera_config.py")
        return

    print("Bắt đầu giám sát...")
    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.5)
            continue

        faces = detect_faces(frame)
        for (x,y,w,h) in faces:
            face_crop = frame[y:y+h, x:x+w].copy()
            name, distance = recognizer.recognize(face_crop, threshold=0.42)  # threshold có thể chỉnh
            label = name if name else "Unknown"
            color = (0,255,0) if name else (0,0,255)
            cv2.rectangle(frame, (x,y), (x+w, y+h), color, 2)
            cv2.putText(frame, f"{label} {distance:.2f}" if distance else label, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

            # xử lý lưu log + cảnh báo
            if not name:
                img_path = save_event_img(face_crop)
                log_event(None, "Unknown", img_path, distance)
                threading.Thread(target=play_alert, daemon=True).start()
            else:
                img_path = save_event_img(face_crop)
                log_event(name, "Known", img_path, distance)

        cv2.imshow("Intrusion Detection (DeepFace + MySQL)", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main_loop()
