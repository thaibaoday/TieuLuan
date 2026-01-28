# precompute_embeddings.py
from recognition_deepface import DeepFaceRecognizer

if __name__ == "__main__":
    r = DeepFaceRecognizer(db_path="dataset_faces", model_name="Facenet")
    print("Đã load embeddings, tổng:", len(r.embedding_db))
    # lưu cache nếu cần (hiện ta lưu trong memory)
