import os
from pathlib import Path

# Thư mục gốc backend
BASE_DIR = Path(__file__).resolve().parent.parent

# Tên model YOLO
MODEL_NAME = os.getenv("MODEL_NAME", "yolov8n.pt")

# Ngưỡng confidence mặc định
DEFAULT_CONFIDENCE = float(os.getenv("DEFAULT_CONFIDENCE", "0.25"))

# Dung lượng upload tối đa (MB & bytes)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

# Thời lượng video tối đa (giây) - dùng cho API video ở phần sau
MAX_VIDEO_SECONDS = int(os.getenv("MAX_VIDEO_SECONDS", "10"))

# Danh sách origin được phép gọi CORS
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]