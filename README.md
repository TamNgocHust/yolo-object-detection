# YOLO Object Detection Web App (Code to Cloud)

Ứng dụng web phát hiện đối tượng trên ảnh và video sử dụng mô hình **YOLOv8n**, xây dựng bằng **FastAPI** + **React (Vite)**, đóng gói bằng **Docker Compose + Nginx** và triển khai lên **Render Cloud** kèm phân tích mạng đầy đủ (HTTP, Docker bridge/DNS, DNS công khai, TCP, TLS 1.3, CORS, cold start và bắt gói Wireshark).

* **Repository:** `https://github.com/TamNgocHust/yolo-object-detection`
* **MSSV:** `20224087`

## 1. Liên kết triển khai Cloud (Render)

| Thành phần | URL |
| :--- | :--- |
| **Frontend Web (Static Site)** | https://yolo-object-detection-web.onrender.com |
| **Backend API (Web Service)** | https://yolo-object-detection-api.onrender.com |
| **Health Check** | https://yolo-object-detection-api.onrender.com/health |
| **Swagger / OpenAPI Docs** | https://yolo-object-detection-api.onrender.com/docs |

> **Lưu ý gói Free:** Backend sẽ tự tạm dừng (sleep) sau ~15 phút không có truy cập. Lần mở đầu tiên cần chờ khoảng **30–60 giây** để khởi động lại (đo thực tế: **`41.38s`**).

## 2. Kiến trúc hệ thống

```mermaid
flowchart TB
    subgraph Local["Triển khai Local (Docker Compose + Nginx)"]
        direction LR
        BL["Trình duyệt người dùng"] -->|"HTTP :8080"| NG["Frontend Container (Nginx + React dist)"]
        NG -->|"HTTP :8000 (Docker DNS 127.0.0.11)"| BEL["Backend Container (FastAPI + YOLOv8n)"]
        BEL -->|"File I/O nội bộ"| FSL["/tmp/yolo_results"]
    end

    subgraph Cloud["Triển khai Cloud (Render Free)"]
        direction LR
        BC["Trình duyệt người dùng"] -->|"HTTPS :443 (HTTP/2, TLS 1.3)"| CF["Cloudflare CDN / Edge Proxy"]
        CF -->|"Static Assets"| FE["Render Static Site (React + Vite)"]
        BC -->|"HTTPS :443 + CORS (POST /api/...)"| CF2["Cloudflare Proxy (216.24.57.16/18)"]
        CF2 -->|"Origin routing"| BEC["Render Web Service (Uvicorn + FastAPI)"]
        BEC -->|"Hàm nội bộ (nạp 1 lần)"| M["YOLOv8n (CPU)"]
        BEC -->|"File I/O tạm (ephemeral)"| FSC["/tmp/yolo_results"]
        GH["GitHub (main)"] -->|"HTTPS / Git integration"| BEC
        GH -->|"HTTPS / Git integration"| FE
    end
```

## 3. Công nghệ sử dụng & Cấu trúc thư mục

* **Backend:** Python 3.12, FastAPI, Uvicorn, Ultralytics (`yolov8n.pt`), PyTorch CPU, OpenCV (headless), Pillow, Pytest.
* **Frontend:** React, Vite (`v8.4.6`), Fetch API (`FormData`).
* **Hạ tầng:** Docker (multi-stage build, non-root `appuser`), Docker Compose, Nginx (`1.27-alpine`), Render (Web Service + Static Site).
* **Phân tích mạng:** `curl`, `dig`, `ss`, `tcpdump` / `nicolaka/netshoot`, Wireshark, Chrome DevTools.

```text
yolo-object-detection/
├── backend/
│   ├── app/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   └── nginx.conf
├── network/
│   ├── week2.pcapng
│   ├── week2_network.txt / week2_dns.txt / week2_links.txt / week2_ss.txt
│   ├── week3.pcapng
│   └── week3_dns.txt / week3_tls.txt / week3_timing.txt / week3_oversize.txt
├── docs/
│   └── screenshots/
├── NETWORK.md
├── README.md
├── compose.yaml
├── .env.example
├── .gitignore
└── .dockerignore
```

## 4. Danh sách API

| Method | Endpoint | Tham số | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | — | Kiểm tra trạng thái server và mô hình đã nạp |
| `POST` | `/api/detect/image` | `file` (JPG/JPEG/PNG ≤ 20 MB), `confidence` (mặc định `0.25`) | Nhận diện đối tượng trên ảnh; trả về JSON gồm `filename`, `processing_time`, `confidence_threshold`, `total_objects`, `detections` (`class_id`, `class_name`, `confidence`, `bbox`) và ảnh đã vẽ bounding box |
| `POST` | `/api/detect/video` | `file` (MP4 ≤ 20 MB, ≤ 10s), `confidence` | Nhận diện theo từng frame (resize rộng tối đa `640px`), lưu tạm và trả về `video_url` |
| `GET` | `/api/results/{filename}` | `filename` (UUID `.mp4`) | Tải/phát file video kết quả (tự dọn sau TTL `600s`) |

## 5. Hướng dẫn chạy

### 5.1. Chạy bằng Docker Compose (khuyến nghị)
```bash
cd yolo-object-detection
docker compose up --build -d
docker compose ps
```
Truy cập ứng dụng tại **`http://localhost:8080`** (cùng origin nhờ Nginx reverse proxy).

Xem log và dừng hệ thống:
```bash
docker compose logs -f
docker compose down
```

### 5.2. Chạy phát triển cục bộ (không dùng Docker)
**Backend:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install torch torchvision --index-url [https://download.pytorch.org/whl/cpu](https://download.pytorch.org/whl/cpu)
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Frontend (terminal khác):**
```bash
cd frontend
npm ci
VITE_API_BASE_URL=http://localhost:8000 npm run dev
```
Truy cập **`http://localhost:5173`** (tài liệu API tại `http://localhost:8000/docs`).

## 6. Triển khai trên Render & Quy trình Rollback

### Cấu hình dịch vụ
* **Backend (`yolo-object-detection-api` – Web Service, Docker):**
  * Root Directory: `backend`
  * Health Check Path: `/health`
  * Biến môi trường chính: `MODEL_NAME=yolov8n.pt`, `DEFAULT_CONFIDENCE=0.25`, `MAX_UPLOAD_MB=20`, `MAX_VIDEO_SECONDS=10`, `MAX_VIDEO_WIDTH=640`, `ALLOWED_ORIGINS=https://yolo-object-detection-web.onrender.com,http://localhost:5173` *(không lưu secret vào repo)*.
* **Frontend (`yolo-object-detection-web` – Static Site):**
  * Root Directory: `frontend`
  * Build Command: `npm ci && npm run build`
  * Publish Directory: `dist`
  * Biến môi trường: `VITE_API_BASE_URL=https://yolo-object-detection-api.onrender.com` *(không có dấu `/` ở cuối)*.

### Rollback về phiên bản cũ khi bản mới lỗi
1. Đăng nhập Render Dashboard → mở service bị lỗi (`yolo-object-detection-api` hoặc `yolo-object-detection-web`).
2. Vào mục **Deploys** / **Events**, chọn một bản deploy trước đó đã chạy ổn định.
3. Thực hiện **Rollback** (hoặc chọn deploy lại đúng commit ổn định cũ trên GitHub).
4. Sau khi trạng thái quay lại **Live**, kiểm tra lại `https://yolo-object-detection-api.onrender.com/health` và thử nhận diện 1 ảnh từ giao diện Frontend.

## 7. Kết quả thực nghiệm & Giới hạn hệ thống

| Hạng mục | Số liệu đo thực tế |
| :--- | :--- |
| Nhận diện ảnh trên Local (`davidgoggins.jpg`) | `3` đối tượng (`person`), `0.0892s` |
| Nhận diện ảnh (`davidgoggins.jpg`, Swagger `/docs`) | `3` đối tượng (`person`), `processing_time = 0.4303s` |
| Nhận diện ảnh trên Frontend HTTPS (Cloud) | `3` đối tượng (`person`: `88.84%`, `88.13%`, `85.93%`), `1.5164s` |
| Nhận diện video `9.1s` (`273 frame`) trên Local CPU | Xử lý xong trong **`18.2822s`** |
| Nhận diện video `9.1s` (`273 frame`) trên Cloud Free | Mất **`167.964s`** CPU, dễ treo / lỗi tải file tạm |
| Nhận diện video `5s` (`toptop1_5s.mp4`) trên Cloud Free | Xử lý và tải về thành công (`detected_toptop1_5s`, `person 0.92`) |
| Latency `/health` (Cold start vs Warm) | **`41.38s`** (cold) so với **`0.29s`** (warm) |
| Kiểm thử file vượt 20 MB (`21 MiB`) trên Cloud | `HTTP/2 413` từ FastAPI/Uvicorn (`File size exceeds upload limit (20 MB).`) |

**Giới hạn hiện tại & hướng cải tiến:**
* **Render Free (512 MB RAM, 0.1 CPU):** clip ngắn **5s** chạy ổn, nhưng clip dài hơn (~**9.1s**) mất tới `167.964s` và dễ bị treo, nghẽn CPU hoặc khởi động lại làm mất file tạm.
* **Ephemeral filesystem:** file video kết quả lưu tại `/tmp/yolo_results` sẽ mất khi container sleep, restart hoặc redeploy.
* **Cold start:** độ trễ lần gọi đầu tiên sau khi nghỉ (~`41.38s`).
* **Độ tin cậy mô hình:** YOLOv8n ưu tiên tốc độ trên CPU nên kết quả phụ thuộc góc chụp, ánh sáng và ngưỡng `confidence`; luôn hiển thị điểm tin cậy để người dùng tự đối chiếu.
* **Hướng cải tiến:** tách xử lý video thành hàng đợi bất đồng bộ (background worker), lưu video kết quả lên object storage (S3/R2), nén codec H.264 để trình duyệt phát trực tiếp mượt hơn, hoặc nâng cấp gói tính toán có CPU/RAM cao hơn.

## 8. Ảnh chụp minh họa

### Ứng dụng Local
![Local Image Detection](docs/screenshots/local_image_result.png)
![Local Video Detection](docs/screenshots/local_video_result.png)

### Triển khai Cloud (Render HTTPS)
![Cloud Health Check](docs/screenshots/cloud_health.png)
![Cloud Image Detection](docs/screenshots/cloud_image_result.png)
![Cloud Video 5s Result](docs/screenshots/cloud_video_5s_result.png)
![Cloud Video 9s Performance](docs/screenshots/cloud_video_9s_hang.png)

### Phân tích gói tin Wireshark
![Wireshark Week 2 DNS TCP HTTP](docs/screenshots/week2_wireshark.png)
![Wireshark Week 3 DNS TCP TLS](docs/screenshots/week3_wireshark.png)

## 9. Khai báo sử dụng công cụ AI

Trong quá trình thực hiện mini-project, tôi có sử dụng công cụ AI (Gemini) để hỗ trợ gợi ý cấu trúc code, viết Dockerfile/Nginx/Compose, hướng dẫn lệnh thu thập số liệu mạng và soạn thảo khung tài liệu báo cáo (`README.md`, `NETWORK.md`). Toàn bộ quá trình chạy thử nghiệm, deploy lên Render, kiểm thử API/giao diện, đo độ trễ, bắt gói tin (`week2.pcapng`, `week3.pcapng`) và xác minh số liệu trong báo cáo đều được thực hiện trực tiếp trên máy và tài khoản Cloud của cá nhân; tôi hiểu rõ mã nguồn và luồng mạng để trình bày khi demo.

## 10. Tự đánh giá cá nhân

Qua đồ án này, tôi đã tự tay hoàn thiện toàn bộ chu trình xây dựng và triển khai một ứng dụng web AI từ máy cá nhân lên Cloud: xây dựng backend FastAPI tích hợp mô hình YOLOv8n nạp một lần trong bộ nhớ kèm kiểm tra định dạng/kích thước file và xử lý ảnh/video; xây dựng giao diện React + Vite; đóng gói hai container chạy bằng một lệnh `docker compose up` thông qua Nginx reverse proxy; và triển khai tách biệt lên Render Static Site và Web Service.

Về kiến thức Mạng máy tính, tôi hiểu sâu hơn cách các tầng phối hợp trong thực tế thông qua số liệu tự đo và file bắt gói Wireshark: sự khác biệt giữa địa chỉ loopback (`127.0.0.1`) và