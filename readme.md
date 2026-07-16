# Security AI

Hệ thống giám sát camera bằng YOLO, ByteTrack và FastAPI. Pipeline AI chạy nền độc lập với dashboard, hỗ trợ nhiều camera, tự kết nối lại nguồn RTSP và cung cấp PWA cài được lên điện thoại.

## Khả năng hiện tại

- Webcam, video file, HTTP stream và camera IP RTSP.
- Nhiều camera với worker, state, recording và snapshot riêng.
- Dùng chung YOLO model giữa các worker để hạn chế bộ nhớ GPU.
- Detection, tracking, phân tích hành vi, đánh giá rủi ro và cảnh báo.
- Ghi video theo đoạn, lưu snapshot và xuất incident report PDF.
- Dashboard realtime, WebSocket và AI Assistant.
- Đăng nhập bằng session cookie HttpOnly, rate limit và khóa WebSocket.
- SQLite cho local hoặc PostgreSQL cho production.
- Docker Compose với PostgreSQL và Caddy HTTPS.
- GitHub Actions kiểm tra Python, PWA và Docker Compose.

## Chạy local

```powershell
cd "D:\Project\Security AI"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
cd ai
..\.venv\Scripts\python.exe -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

Mở:

- Dashboard: `http://127.0.0.1:8000/dashboard`
- Health: `http://127.0.0.1:8000/health`
- API docs: `http://127.0.0.1:8000/docs`

## Cấu hình camera

Webcam tích hợp hoặc USB:

```env
CAMERA_ID=camera-01
CAMERA_NAME=Camera 01
CAMERA_SOURCE=0
```

Camera IP RTSP:

```env
CAMERA_ID=front-gate
CAMERA_NAME=Camera cổng chính
CAMERA_SOURCE=rtsp://username:password@192.168.1.100:554/stream1
```

Video file dùng để demo:

```env
CAMERA_SOURCE=ai/recordings/2026-07-16/10-55-09.mp4
CAMERA_LOOP_FILE=true
RECORDING_ENABLED=false
SNAPSHOT_ENABLED=false
```

Nhiều camera được khai báo bằng JSON một dòng:

```env
CAMERAS_JSON=[{"id":"front-gate","name":"Cổng chính","source":"rtsp://user:password@192.168.1.100:554/stream1"},{"id":"warehouse","name":"Nhà kho","source":"rtsp://user:password@192.168.1.101:554/stream1"}]
```

ID camera chỉ gồm chữ thường, số, `_` và `-`. Không commit `.env` vì URL RTSP chứa tài khoản camera.

## Kiểm tra camera thật

Chạy probe trước khi bật AI. Công cụ này không tải YOLO, không lưu video và tự ẩn tài khoản trong URL khi in kết quả:

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.camera_probe --duration-seconds 30 --minimum-success-rate 0.95
```

Kiểm tra riêng một camera trong 24 giờ:

```powershell
..\.venv\Scripts\python.exe -m tools.camera_probe --camera-id front-gate --duration-seconds 86400 --sample-fps 1 --minimum-frames 82000 --minimum-success-rate 0.95
```

Mã thoát bằng `0` khi camera đạt ngưỡng. Kết quả JSON gồm thời gian nhận frame đầu tiên, độ phân giải, tỷ lệ đọc thành công và số lần kết nối lại. RTSP mặc định dùng TCP; đổi `CAMERA_RTSP_TRANSPORT=udp` chỉ khi camera hoặc mạng nội bộ yêu cầu.

Worker dùng exponential backoff từ `CAMERA_RECONNECT_SECONDS` đến `CAMERA_RECONNECT_MAX_SECONDS`. Health API hiển thị thời điểm mất kết nối, số lần phục hồi và thời gian chờ trước lần thử tiếp theo.

## Authentication

Local development mặc định chưa bắt buộc đăng nhập. Trước khi cho phép thiết bị khác truy cập, cấu hình:

```env
AUTH_ENABLED=true
AUTH_USERNAME=admin
AUTH_PASSWORD=replace-with-a-strong-password
AUTH_SECRET=replace-with-at-least-32-random-characters
AUTH_COOKIE_SECURE=false
```

Tạo secret ngẫu nhiên:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Khi chạy qua HTTPS, đặt `AUTH_COOKIE_SECURE=true`. Dashboard sẽ tự hiển thị màn hình đăng nhập; video, API và WebSocket đều dùng cùng session cookie.

## Database

Nếu không cấu hình `DATABASE_URL`, project dùng `security_ai.db` ở thư mục gốc.

PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg2://security_ai:password@localhost:5432/security_ai
```

Schema được tạo tự động. Database SQLite cũ được bổ sung `camera_id` và trạng thái alert khi khởi động.

## Triển khai Docker và HTTPS

Docker deployment phù hợp camera IP RTSP. Model `ai/yolo11m.pt` được mount vào container và không đưa vào Git.

Cấu hình tối thiểu trong `.env`:

```env
POSTGRES_PASSWORD=replace-with-database-password
AUTH_USERNAME=admin
AUTH_PASSWORD=replace-with-a-strong-password
AUTH_SECRET=replace-with-a-random-secret
SECURITY_AI_DOMAIN=security.example.com
CAMERA_SOURCE=rtsp://username:password@192.168.1.100:554/stream1
```

Khởi động:

```powershell
docker compose up -d --build
docker compose ps
```

Caddy tự cấp HTTPS khi domain trỏ đúng về server và cổng `80/443` được mở. Không mở trực tiếp cổng RTSP của camera ra Internet.

Dừng hệ thống:

```powershell
docker compose down
```

Không dùng `docker compose down -v` nếu muốn giữ dữ liệu PostgreSQL.

## API multi-camera

- `GET /cameras`
- `GET /cameras/{camera_id}/health`
- `GET /cameras/{camera_id}/state`
- `GET /cameras/{camera_id}/video_feed`
- `POST /cameras/{camera_id}/restart`
- `GET /cameras/{camera_id}/snapshots`
- `GET /cameras/{camera_id}/recordings/dates`

Các URL cũ như `/state` và `/video_feed` vẫn trỏ tới camera mặc định.

## Kiến trúc

```text
Camera USB/RTSP
    -> Camera registry + worker riêng
    -> Shared YOLO inference lock
    -> ByteTrack + Behavior + Risk + Alert
    -> SQLite/PostgreSQL + Snapshot + Recording
    -> FastAPI + Auth + WebSocket
    -> Caddy HTTPS + PWA
```

WebRTC và push notification là lớp tiếp theo. Hai tính năng này sẽ sử dụng identity hiện tại và HTTPS để tránh phát video hoặc gửi cảnh báo cho thiết bị chưa đăng nhập.
