# register_face.py
import os
import cv2
from db_mysql import add_user
from recognition_deepface import DeepFaceRecognizer

def register_person(name, num_images=10, use_camera_index=0):
    base = "dataset_faces"
    person_dir = os.path.join(base, name)
    os.makedirs(person_dir, exist_ok=True)

    cap = cv2.VideoCapture(use_camera_index)
    print("Nhấn SPACE để chụp, 'q' để thoát")
    count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Không lấy được camera")
            break
        cv2.putText(frame, f"{name} - {count}/{num_images}", (10,30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,255,0), 2)
        cv2.imshow("Register", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == 32:  # SPACE
            path = os.path.join(person_dir, f"{name}_{count}.jpg")
            cv2.imwrite(path, frame)
            print("Saved", path)
            count += 1
            if count >= num_images:
                break
        elif key == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

    # add user to MySQL
    add_user(name, person_dir)
    # rebuild embeddings
    recognizer = DeepFaceRecognizer(db_path="dataset_faces")
    print("Reloaded embeddings:", len(recognizer.embedding_db))

if __name__ == "__main__":
    person = input("Tên người (không dấu): ").strip()
    register_person(person, num_images=8)
