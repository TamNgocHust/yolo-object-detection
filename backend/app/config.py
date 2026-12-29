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

# Giới hạn xử lý video
MAX_VIDEO_SECONDS = int(os.getenv("MAX_VIDEO_SECONDS", "10"))
MAX_VIDEO_WIDTH = int(os.getenv("MAX_VIDEO_WIDTH", "640"))

# Thư mục lưu video kết quả & thời gian tự xóa (giây)
RESULTS_DIR = Path(os.getenv("RESULTS_DIR", "/tmp/yolo_results"))
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
RESULT_TTL_SECONDS = int(os.getenv("RESULT_TTL_SECONDS", "600"))

# Danh sách origin được phép gọi CORS
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]