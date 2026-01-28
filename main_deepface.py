import cv2
from recognition_deepface import recognize_face
from detection import detect_faces
from db import init_db, log_event
from camera_config import CAPTURE_SOURCE
import os

def main():
    init_db()
    cap = cv2.VideoCapture(CAPTURE_SOURCE) 
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        faces = detect_faces(frame)
        for (x, y, w, h) in faces:
            face_crop = frame[y:y+h, x:x+w]
            name = recognize_face(face_crop)

            color = (0, 255, 0) if name != "Unknown" else (0, 0, 255)
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
            cv2.putText(frame, name, (x, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

            if name == "Unknown":
                log_event(name, "CẢNH BÁO XÂM NHẬP")
                print("[ALERT] Phát hiện người lạ!")

        cv2.imshow("AI Intrusion Detection", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
