# WEEK 1 – HTTP AND CLIENT-SERVER

## Question 1 – Socket lắng nghe, HTTP Request và Response

### Evidence
Output `ss -ltnp`:
```text
LISTEN 0      2048          0.0.0.0:8000       0.0.0.0:*    users:(("python",pid=89077,fd=3),("uvicorn",pid=32504,fd=3))
```

Output `curl -v -F "file=@$HOME/samples/20224087_test.jpg" http://localhost:8000/api/detect/image -o /tmp/res.json`:
```text
- Host localhost:8000 was resolved.
- IPv6: ::1
- IPv4: 127.0.0.1
*   Trying [::1]:8000...
- connect to ::1 port 8000 from ::1 port 41206 failed: Connection refused
*   Trying 127.0.0.1:8000...
- Connected to localhost (127.0.0.1) port 8000
> POST /api/detect/image HTTP/1.1
> Host: localhost:8000
> User-Agent: curl/8.5.0
> Accept: */*
> Content-Length: 22247
> Content-Type: multipart/form-data; boundary=------------------------iNKRdmQL6h5PqhsFD2i10S
>
} [22247 bytes data]
- We are completely uploaded and fine
< HTTP/1.1 200 OK
< date: Tue, 29 Dec 2026 22:29:10 GMT
< server: uvicorn
< content-length: 59638
< content-type: application/json
< vary: Origin
<
{ [59638 bytes data]
100 81885  100 59638  100 22247   509k   190k --:--:-- --:--:-- --:--:--  720k
- Connection #0 to host localhost left intact
```

### Analysis
* **Request line:** `POST /api/detect/image HTTP/1.1`
* **Header `Content-Type`:** `multipart/form-data; boundary=...` (dùng để gửi file nhị phân kèm trường text trong cùng một HTTP body; `boundary` là chuỗi phân cách duy nhất để server biết ranh giới từng phần).
* **Header `Content-Length`:** tổng kích thước (byte) của toàn bộ HTTP body (gồm header con, dữ liệu ảnh và boundary đóng).
* **Mã trạng thái:** `HTTP/1.1 200 OK`.
* **Socket lắng nghe:** `ss -ltnp` hiển thị `0.0.0.0:8000` thuộc tiến trình `python`/`uvicorn`.

---

## Question 2 – Lỗi CORS khi tách cổng Frontend và Backend

### Evidence
![CORS Error Console](docs/screenshots/week1_cors_console.png)
![Backend Still Returns 200 OK](docs/screenshots/week1_cors_server_200.png)

*(Lưu ý: đổi tên 2 file ảnh cũ `image.png` và `image-1.png` thành đúng tên trong `docs/screenshots/`, hoặc giữ nguyên đường dẫn thực tế của bạn.)*

### Analysis
Origin gồm bộ ba `(scheme, host, port)`. `http://localhost:5173` và `http://localhost:8000` khác cổng (`5173 != 8000`) nên là 2 origin khác nhau. CORS là cơ chế bảo mật phía trình duyệt: server vẫn nhận ảnh, chạy YOLO và trả `200 OK`, nhưng trình duyệt thấy thiếu header `Access-Control-Allow-Origin` nên chặn JavaScript đọc response.

---

## Question 3 – Kiểm tra định dạng và giới hạn dung lượng (415 & 413)

### Evidence
File sai định dạng / hỏng:
```text
HTTP/1.1 415 Unsupported Media Type
date: Tue, 29 Dec 2026 22:41:43 GMT
server: uvicorn
content-length: 44
content-type: application/json
vary: Origin

{"detail":"Invalid or corrupted image file"}
```

File vượt giới hạn dung lượng:
```text
HTTP/1.1 100 Continue

HTTP/1.1 413 Request Entity Too Large
date: Tue, 29 Dec 2026 22:41:43 GMT
server: uvicorn
content-length: 52
content-type: application/json
vary: Origin
```

---

## Question 4 – Tính thời gian truyền mạng vs. thời gian xử lý YOLO

Quy ước thập phân: $1\text{ MB} = 8\text{ Mb}$.
* **Dung lượng giả định:** $20\text{ MB} = 20 \times 8 = 160\text{ Mb}$.
* **Qua đường truyền `10 Mb/s`:** $T = 160 / 10 = 16\text{ s}$.
* **Qua đường truyền `100 Mb/s`:** $T = 160 / 100 = 1.6\text{ s}$.

### Analysis
* Với mạng yếu (`10 Mb/s`), riêng thời gian upload video 20 MB đã mất khoảng **16 giây**, nên băng thông tải lên là một nút thắt lớn.
* Với mạng nhanh (`1