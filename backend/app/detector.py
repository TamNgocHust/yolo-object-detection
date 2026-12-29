import base64
import threading
import cv2
import numpy as np
from ultralytics import YOLO

from app.config import MODEL_NAME

# Model dùng chung, chỉ nạp một lần vào RAM
_model = None
_model_lock = threading.Lock()


def get_model() -> YOLO:
    """Lazy-load YOLO model để tránh nạp lại ở mỗi request."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                print(f"Loading YOLO model: {MODEL_NAME}")
                _model = YOLO(MODEL_NAME)
                print("YOLO model loaded successfully!")
    return _model


def detect_image(image_bytes: bytes, confidence: float) -> dict:
    """Phát hiện đối tượng trong ảnh từ dữ liệu bytes."""
    # 1. Giải mã bytes thành ma trận ảnh BGR cho OpenCV
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid or corrupted image file")

    # 2. Chạy inference YOLOv8
    model = get_model()
    results = model.predict(
        source=image,
        conf=confidence,
        verbose=False,
    )
    result = results[0]

    # 3. Trích xuất thông tin bounding box
    detections = []
    if result.boxes is not None:
        for box in result.boxes:
            coordinates = box.xyxy[0].cpu().tolist()
            class_id = int(box.cls[0].item())
            score = float(box.conf[0].item())
            class_name = result.names[class_id]

            detections.append({
                "class_id": class_id,
                "class_name": class_name,
                "confidence": round(score, 4),
                "bbox": [round(float(x), 2) for x in coordinates],
            })

    # 4. Vẽ bounding box lên ảnh
    annotated_image = result.plot()

    # 5. Mã hóa ảnh kết quả thành JPEG Base64 (quality=85 cho nhẹ response)
    success, encoded_image = cv2.imencode(
        ".jpg",
        annotated_image,
        [int(cv2.IMWRITE_JPEG_QUALITY), 85],
    )
    if not success:
        raise RuntimeError("Cannot encode output image")

    image_base64 = base64.b64encode(encoded_image.tobytes()).decode("utf-8")

    return {
        "total_objects": len(detections),
        "detections": detections,
        "annotated_image": image_base64,
    }