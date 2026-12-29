import time
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import re
from pathlib import Path
from fastapi.responses import FileResponse

from app.config import RESULTS_DIR, RESULT_TTL_SECONDS
from app import detector
from app.config import (
    ALLOWED_ORIGINS,
    DEFAULT_CONFIDENCE,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_MB,
)

app = FastAPI(
    title="YOLO Object Detection API",
    description="Object detection using YOLOv8n",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "YOLO Object Detection API",
    }


@app.post("/api/detect/image")
def detect_image_api(
    file: UploadFile = File(...),
    confidence: float = Form(DEFAULT_CONFIDENCE),
):
    # 1. Kiểm tra định dạng MIME khai báo
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=415,
            detail="Unsupported image format (use JPG, PNG, or WEBP).",
        )

    # 2. Kiểm tra ngưỡng confidence
    if not 0.0 <= confidence <= 1.0:
        raise HTTPException(
            status_code=400,
            detail="Confidence must be between 0 and 1.",
        )

    # 3. Đọc tối đa MAX_UPLOAD_BYTES + 1 để tránh ngốn RAM
    image_bytes = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty file.",
        )

    # 4. Kiểm tra dung lượng
    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds upload limit ({MAX_UPLOAD_MB} MB).",
        )

    # 5. Chạy YOLO (file text đổi đuôi .jpg không giải mã được -> trả 415)
    start_time = time.perf_counter()
    try:
        result = detector.detect_image(image_bytes, confidence)
    except ValueError as error:
        raise HTTPException(
            status_code=415,
            detail=str(error),
        )
    except Exception as error:
        print(f"Detection error: {error}")
        raise HTTPException(
            status_code=500,
            detail="Internal detection error.",
        )

    processing_time = time.perf_counter() - start_time

    # 6. Trả kết quả JSON
    return {
        "filename": file.filename,
        "processing_time": round(processing_time, 4),
        "confidence_threshold": confidence,
        **result,
    }
    SAFE_RESULT_RE = re.compile(r"^[a-f0-9]{32}\.mp4$")


def cleanup_old_results() -> None:
    """Xóa các video kết quả đã quá hạn TTL để tiết kiệm dung lượng."""
    now = time.time()
    for path in RESULTS_DIR.glob("*.mp4"):
        try:
            if now - path.stat().st_mtime > RESULT_TTL_SECONDS:
                path.unlink()
        except OSError:
            pass


@app.post("/api/detect/video")
def detect_video_api(
    file: UploadFile = File(...),
    confidence: float = Form(DEFAULT_CONFIDENCE),
):
    cleanup_old_results()

    # 1. Kiểm tra confidence
    if not 0.0 <= confidence <= 1.0:
        raise HTTPException(
            status_code=400,
            detail="Confidence must be between 0 and 1.",
        )

    # 2. Đọc file có giới hạn dung lượng
    video_bytes = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not video_bytes:
        raise HTTPException(status_code=400, detail="Empty file.")

    if len(video_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds upload limit ({MAX_UPLOAD_MB} MB).",
        )

    # 3. Kiểm tra đuôi .mp4 và chữ ký container MP4 ('ftyp')
    ext = Path(file.filename or "").suffix.lower()
    if ext != ".mp4" or len(video_bytes) < 12 or video_bytes[4:8] != b"ftyp":
        raise HTTPException(
            status_code=415,
            detail="Unsupported video format (only valid MP4 is accepted).",
        )

    # 4. Chạy YOLO trên từng frame
    start_time = time.perf_counter()
    try:
        result = detector.detect_video(video_bytes, confidence)
    except OverflowError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=415, detail=str(error))
    except Exception as error:
        print(f"Video detection error: {error}")
        raise HTTPException(status_code=500, detail="Internal video detection error.")

    processing_time = time.perf_counter() - start_time
    result_filename = result.pop("result_filename")

    return {
        "filename": file.filename,
        "processing_time": round(processing_time, 4),
        "confidence_threshold": confidence,
        **result,
        "video_url": f"/api/results/{result_filename}",
    }

SAFE_RESULT_RE = re.compile(r"^[a-f0-9]{32}\.mp4$")
@app.get("/api/results/{filename}")
def get_result_video(filename: str):
    if not SAFE_RESULT_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    path = RESULTS_DIR / filename
    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Result video not found (may have expired).",
        )

    return FileResponse(path, media_type="video/mp4")