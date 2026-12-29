FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .

# Cài PyTorch bản CPU trước để image nhẹ và build nhanh
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

# Cài thư viện hệ thống mà OpenCV/ultralytics yêu cầu trên bản slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libxcb1 \
    && rm -rf /var/lib/apt/lists/*

COPY app ./app

# Tạo user thường để không chạy container bằng quyền root
RUN useradd -m appuser && mkdir -p /tmp/yolo_results && chown -R appuser:appuser /app /tmp/yolo_results
USER appuser

# Tải sẵn trọng số YOLOv8n vào image
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
