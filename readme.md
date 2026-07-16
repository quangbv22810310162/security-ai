# Security AI

Hệ thống giám sát camera bằng YOLO, ByteTrack và FastAPI. Pipeline AI chạy nền độc lập với dashboard, tự kết nối lại nguồn camera và cung cấp dashboard dạng PWA có thể cài lên điện thoại.

## Tính năng hiện tại

- Nhận nguồn từ webcam, video file, HTTP stream hoặc camera IP RTSP.
- Tự reconnect khi camera mất kết nối.
- Detection, tracking, phân tích hành vi, đánh giá rủi ro và cảnh báo.
- Ghi video theo đoạn, lưu snapshot và incident report PDF.
- Dashboard realtime, WebSocket, AI Assistant và lịch sử recording.
- Health API tại `/health` để kiểm tra worker và camera.
- PWA cài được từ dashboard trên trình duyệt hỗ trợ.

## Cài đặt

```powershell
cd "D:\Project\Security AI"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Model mặc định là `ai/yolo11m.pt`. Có thể thay đường dẫn bằng `MODEL_PATH` trong `.env`.

## Cấu hình camera

Webcam tích hợp hoặc USB:

```env
CAMERA_SOURCE=0
```

Camera IP RTSP:

```env
CAMERA_NAME=Camera cổng chính
CAMERA_SOURCE=rtsp://username:password@192.168.1.100:554/stream1
```

Video file dùng để demo hoặc kiểm thử:

```env
CAMERA_SOURCE=ai/recordings/2026-07-16/10-55-09.mp4
CAMERA_LOOP_FILE=true
RECORDING_ENABLED=false
SNAPSHOT_ENABLED=false
```

Không commit `.env` vì URL RTSP có thể chứa tài khoản camera.

## Chạy API và dashboard

```powershell
cd "D:\Project\Security AI\ai"
..\.venv\Scripts\python.exe -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

Mở:

- Dashboard: `http://127.0.0.1:8000/dashboard`
- Health: `http://127.0.0.1:8000/health`
- API docs: `http://127.0.0.1:8000/docs`

Điện thoại cùng mạng LAN có thể truy cập `http://<IP-máy-chạy-AI>:8000/dashboard`. Để cài PWA và dùng ngoài Internet, cần đặt backend sau HTTPS reverse proxy; không mở trực tiếp cổng RTSP của camera ra Internet.

## Kiến trúc runtime

```text
Camera USB/RTSP
    -> Camera worker nền
    -> YOLO + ByteTrack
    -> Behavior + Risk + Alert
    -> SQLite + Snapshot + Recording
    -> FastAPI + WebSocket + PWA
```

Mỗi tiến trình API hiện quản lý một camera. Bước tiếp theo để chạy nhiều camera là tạo camera registry và một worker riêng cho từng nguồn.
