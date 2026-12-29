from fastapi.testclient import TestClient
from app import detector
from app.main import app

client = TestClient(app)


def test_health_check():
    """Kiểm tra server đang hoạt động."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_invalid_file_type():
    """Chặn file không phải ảnh theo MIME type."""
    response = client.post(
        "/api/detect/image",
        files={"file": ("test.txt", b"Hello World", "text/plain")},
        data={"confidence": "0.25"},
    )
    assert response.status_code == 415


def test_fake_image_content():
    """Chặn file text giả danh đuôi .jpg (kiểm tra nội dung thật)."""
    response = client.post(
        "/api/detect/image",
        files={"file": ("fake.jpg", b"not an image", "image/jpeg")},
        data={"confidence": "0.25"},
    )
    assert response.status_code == 415


def test_invalid_confidence():
    """Chặn ngưỡng confidence ngoài [0, 1]."""
    response = client.post(
        "/api/detect/image",
        files={"file": ("test.jpg", b"fake-image-data", "image/jpeg")},
        data={"confidence": "1.5"},
    )
    assert response.status_code == 400


def test_valid_image_upload(monkeypatch):
    """Kiểm tra cấu trúc JSON trả về (mock detector để tách khỏi model)."""
    def fake_detect_image(image_bytes, confidence):
        return {
            "total_objects": 1,
            "detections": [
                {
                    "class_id": 0,
                    "class_name": "person",
                    "confidence": 0.95,
                    "bbox": [10.0, 20.0, 100.0, 200.0],
                }
            ],
            "annotated_image": "dGVzdA==",
        }

    monkeypatch.setattr(detector, "detect_image", fake_detect_image)

    response = client.post(
        "/api/detect/image",
        files={"file": ("test.jpg", b"fake-image-data", "image/jpeg")},
        data={"confidence": "0.25"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_objects"] == 1
    assert data["detections"][0]["class_name"] == "person"
    assert data["filename"] == "test.jpg"