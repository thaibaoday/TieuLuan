import os
import cv2
import numpy as np
import tempfile
from deepface import DeepFace
import tensorflow as tf

# 🔹 Cấu hình TensorFlow để tránh chiếm hết GPU
# gpus = tf.config.list_physical_devices('GPU')
# if gpus:
#     try:
#         for gpu in gpus:
#             tf.config.experimental.set_memory_growth(gpu, True)
#         print(" TensorFlow GPU memory growth enabled.")
#     except Exception as e:
#         print(" GPU memory config error:", e)


# 🔹 Hàm tính khoảng cách cosine
def findCosineDistance(vector1, vector2):
    """Tính khoảng cách cosine giữa hai vector."""
    a = np.dot(vector1, vector2)
    b = np.linalg.norm(vector1) * np.linalg.norm(vector2)
    return 1 - (a / b) if b != 0 else 0


class DeepFaceRecognizer:
    def __init__(self, db_path="dataset_faces", model_name="Facenet512", detector_backend="skip"):
        """
        detector_backend: 'skip' -> Vì ảnh đầu vào đã là mặt cắt sẵn, ta bỏ qua bước detect để tránh lỗi path OpenCV.
        """
        self.db_path = db_path
        self.model_name = model_name
        self.detector_backend = detector_backend  # Đã đổi thành 'skip'

        # 🔹 Tải model 1 lần duy nhất
        print("Đang tải model nhận diện khuôn mặt...")
        DeepFace.build_model(model_name)
        print(f" Model {model_name} đã sẵn sàng!")

        self.embedding_db = []
        self._load_embeddings()

    def _load_embeddings(self):
        """Nạp toàn bộ embeddings từ dataset."""
        self.embedding_db = []
        if not os.path.exists(self.db_path):
            os.makedirs(self.db_path, exist_ok=True)
            return

        for person in os.listdir(self.db_path):
            person_dir = os.path.join(self.db_path, person)
            if not os.path.isdir(person_dir):
                continue
            for img_file in os.listdir(person_dir):
                img_path = os.path.join(person_dir, img_file)
                try:
                    # --- QUAN TRỌNG: Dùng backend='skip' ---
                    rep = DeepFace.represent(
                        img_path=img_path,
                        model_name=self.model_name,
                        enforce_detection=False,
                        detector_backend="skip"  # Bỏ qua detect vì ảnh trong folder đã là mặt
                    )

                    # Chuẩn hóa kết quả
                    if isinstance(rep, list):
                        emb = np.array(rep[0]['embedding'])
                    elif isinstance(rep, dict):
                        emb = np.array(rep['embedding'])
                    else:
                        emb = np.array(rep)

                    self.embedding_db.append((person, emb))
                except Exception as e:
                    print("️ Embed load fail:", img_path, e)

        print(f" Đã nạp {len(self.embedding_db)} embedding khuôn mặt từ cơ sở dữ liệu.")

    def reload(self):
        """Huấn luyện lại (reload embeddings)."""
        self._load_embeddings()

    def _get_embedding_from_bgr(self, face_bgr):
        """Tạo embedding cho khuôn mặt từ ảnh BGR."""
        tmp_fd, tmp_path = tempfile.mkstemp(suffix=".jpg")
        os.close(tmp_fd)
        try:
            cv2.imwrite(tmp_path, face_bgr)

            # --- QUAN TRỌNG: Dùng backend='skip' ---
            rep = DeepFace.represent(
                img_path=tmp_path,
                model_name=self.model_name,
                enforce_detection=False,
                detector_backend="skip"  # GUI đã cắt mặt rồi, chỉ việc tính toán thôi
            )

            if isinstance(rep, list):
                emb = np.array(rep[0]['embedding'])
            elif isinstance(rep, dict):
                emb = np.array(rep['embedding'])
            else:
                emb = np.array(rep)

            return emb
        except Exception as e:
            # print("DeepFace represent error:", e)
            return None
        finally:
            try:
                os.remove(tmp_path)
            except:
                pass

    def recognize(self, face_bgr, threshold=0.30):
        emb = self._get_embedding_from_bgr(face_bgr)
        if emb is None:
            return None, None

        best_name = None
        best_dist = None
        for name, stored_emb in self.embedding_db:
            dist = findCosineDistance(stored_emb, emb)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_name = name

        if best_dist is not None and best_dist < threshold:
            return best_name, float(best_dist)
        else:
            return None, float(best_dist) if best_dist is not None else None