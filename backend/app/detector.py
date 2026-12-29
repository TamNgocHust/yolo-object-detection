import base64
import threading
import cv2
import numpy as np
from ultralytics import YOLO
import tempfile
import uuid
from collections import Counter
from pathlib import Path

from app.config import MAX_VIDEO_SECONDS, MAX_VIDEO_WIDTH, RESULTS_DIR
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
def detect_video(video_bytes: bytes, confidence: float) -> dict:
    """Phát hiện đối tượng trên từng frame của video MP4."""
    result_filename = f"{uuid.uuid4().hex}.mp4"
    output_path = RESULTS_DIR / result_filename
    input_path: Path | None = None
    cap: cv2.VideoCapture | None = None
    writer: cv2.VideoWriter | None = None
    succeeded = False

    try:
        # 1. Ghi bytes ra file tạm để OpenCV đọc được
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            tmp.write(video_bytes)
            input_path = Path(tmp.name)

        cap = cv2.VideoCapture(str(input_path))
        if not cap.isOpened():
            raise ValueError("Cannot open MP4 video file.")

        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or not np.isfinite(fps) or fps <= 0:
            fps = 25.0

        max_allowed_frames = int(np.ceil(MAX_VIDEO_SECONDS * fps)) + 1
        reported_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if reported_frames > max_allowed_frames:
            raise OverflowError(
                f"Video exceeds max allowed duration ({MAX_VIDEO_SECONDS}s)."
            )

        orig_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if orig_w <= 0 or orig_h <= 0:
            raise ValueError("Invalid video frame dimensions.")

        # Giảm độ phân giải nếu video quá rộng để CPU xử lý nhanh hơn
        scale = min(1.0, MAX_VIDEO_WIDTH / orig_w)
        out_w = max(2, (int(orig_w * scale) // 2) * 2)
        out_h = max(2, (int(orig_h * scale) // 2) * 2)

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (out_w, out_h))
        if not writer.isOpened():
            raise RuntimeError("Cannot initialize output video writer.")

        model = get_model()
        total_counts: Counter[str] = Counter()
        max_per_frame: Counter[str] = Counter()
        frames_processed = 0

        # 2. Đọc và inference từng frame
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frames_processed += 1
            if frames_processed > max_allowed_frames:
                raise OverflowError(
                    f"Video exceeds max allowed duration ({MAX_VIDEO_SECONDS}s)."
                )

            if frame.shape[1] != out_w or frame.shape[0] != out_h:
                frame = cv2.resize(frame, (out_w, out_h))

            result = model.predict(source=frame, conf=confidence, verbose=False)[0]

            frame_counts: Counter[str] = Counter()
            if result.boxes is not None:
                for box in result.boxes:
                    label = result.names[int(box.cls[0].item())]
                    frame_counts[label] += 1
                    total_counts[label] += 1

            for label, cnt in frame_counts.items():
                if cnt > max_per_frame[label]:
                    max_per_frame[label] = cnt

            writer.write(result.plot())

        if frames_processed == 0:
            raise ValueError("Video has no valid frames.")

        succeeded = True
        return {
            "fps": round(float(fps), 2),
            "resolution": f"{out_w}x{out_h}",
            "frames_processed": frames_processed,
            "duration_sec": round(frames_processed / fps, 2),
            "total_detections_per_class": dict(total_counts),
            "max_per_frame": dict(max_per_frame),
            "result_filename": result_filename,
        }
    finally:
        if cap is not None:
            cap.release()
        if writer is not None:
            writer.release()
        if input_path is not None and input_path.exists():
            input_path.unlink()
        if not succeeded and output_path.exists():
            output_path.unlink()