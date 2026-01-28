# admin_manage.py
from db_mysql import list_users, remove_user
import shutil
import os
from recognition_deepface import DeepFaceRecognizer

def show_users():
    rows = list_users()
    for r in rows:
        print(r)

def delete_user(name):
    # xóa folder dataset_faces/name nếu có
    path = os.path.join("dataset_faces", name)
    if os.path.exists(path):
        shutil.rmtree(path)
    # xóa trong DB
    remove_user(name)
    # reload embeddings
    rec = DeepFaceRecognizer(db_path="dataset_faces")
    print("Embeddings reloaded:", len(rec.embedding_db))

if __name__ == "__main__":
    print("Users:")
    show_users()

