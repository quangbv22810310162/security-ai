# Security AI

Hệ thống giám sát camera bằng YOLO, ByteTrackTracker và FastAPI. Pipeline AI chạy nền độc lập với dashboard, hỗ trợ nhiều camera, tự kết nối lại nguồn RTSP và cung cấp PWA cài được lên điện thoại.

## Khả năng hiện tại

- Webcam, video file, HTTP stream và camera IP RTSP.
- Nhiều camera với worker, state, recording và snapshot riêng.
- Dùng chung YOLO model giữa các worker để hạn chế bộ nhớ GPU.
- Detection người, phương tiện, thú nuôi, hành lý và thiết bị; tracking, phân tích hành vi, đánh giá rủi ro và cảnh báo.
- Nhận diện té ngã và nằm bất động theo chuỗi thời gian; chạy được bằng bbox/motion và có thể bật YOLO11 Pose để tăng độ tin cậy về tư thế.
- Ghi video theo đoạn, lưu snapshot và xuất incident report PDF.
- Dashboard realtime, WebSocket và AI Assistant.
- RBAC `admin`, `operator`, `viewer`, camera ACL và WebSocket lọc theo user.
- Đăng ký local, Google Sign-In và phone OTP qua Firebase Authentication.
- Session cookie HttpOnly, rate limit theo IP+tài khoản, thu hồi session khi đổi mật khẩu và bắt đổi mật khẩu tạm.
- Admin tạo tài khoản local, phân quyền camera, khóa/mở user và đặt lại mật khẩu tạm.
- Operator xác nhận, xử lý, đánh dấu báo động nhầm hoặc mở lại cảnh báo.
- Dashboard hậu kiểm AI tính tỷ lệ duyệt, báo động nhầm và precision proxy từ phản hồi thật.
- Audit log ghi nhận thao tác quản trị tài khoản và xử lý cảnh báo.
- Vùng cấm dạng polygon được vẽ trên dashboard và lưu riêng theo từng camera.
- Cảnh báo nền theo từng user/camera qua Telegram, SMS Twilio hoặc Zalo OA.
- Bộ nhớ AI tách riêng theo user và camera, có giới hạn để tránh lộ dữ liệu chéo.
- SQLite cho local hoặc PostgreSQL cho production.
- Docker Compose với PostgreSQL và Caddy HTTPS.
- Readiness check, Prometheus metrics, trang vận hành admin và dọn dữ liệu hết hạn.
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

API docs chỉ được bật ở development. Production chỉ công khai health check tối thiểu và yêu cầu đăng nhập để xem trạng thái chi tiết từng camera.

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

Nhiều camera được khai báo bằng JSON một dòng. Mỗi camera có thể dùng confidence, tốc độ chạy, tốc độ đứng yên, thời gian và ngưỡng té ngã riêng:

```env
CAMERAS_JSON=[{"id":"front-gate","name":"Cổng chính","source":"rtsp://user:password@192.168.1.100:554/stream1","confidence":0.55,"running_speed_threshold":90,"standing_speed_threshold":6,"standing_duration_seconds":12,"loitering_seconds":18,"fall_confirmation_seconds":0.5,"lying_duration_seconds":30},{"id":"warehouse","name":"Nhà kho","source":"rtsp://user:password@192.168.1.101:554/stream1","confidence":0.65}]
```

ID camera chỉ gồm chữ thường, số, `_` và `-`. Không commit `.env` vì URL RTSP chứa tài khoản camera.

### Nhận diện té ngã và nằm bất động

Baseline mặc định kết hợp tỷ lệ bbox, chuyển động rơi theo trục dọc và trạng thái theo thời gian nên vẫn chạy trên CPU mà không cần model thứ hai. Bật pose khi cần giảm nhầm giữa người cúi/ngồi và người nằm:

```env
POSE_ENABLED=true
POSE_MODEL_PATH=yolo11n-pose.pt
POSE_INTERVAL_FRAMES=2
FALL_CONFIRMATION_SECONDS=0.4
LYING_DURATION_SECONDS=30
LYING_MOTION_GRACE_SECONDS=0.5
```

`yolo11n-pose.pt` nhẹ và phù hợp demo/edge hơn SlowFast hoặc Video Swin. Đổi lại, baseline chỉ nhận diện tốt hai hành vi té ngã/nằm bất động; đánh nhau, leo rào và hành động phức tạp vẫn cần dataset video gán nhãn cùng model temporal chuyên biệt. Lần chạy đầu, Ultralytics có thể tải model pose nếu file chưa có. Khi deploy offline, tải model trước và đặt đường dẫn cục bộ trong `POSE_MODEL_PATH`.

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

Worker dùng exponential backoff từ `CAMERA_RECONNECT_SECONDS` đến `CAMERA_RECONNECT_MAX_SECONDS`. API đã xác thực `/cameras/{camera_id}/health` hiển thị thời điểm mất kết nối, số lần phục hồi và thời gian chờ trước lần thử tiếp theo.

### Soak test webcam/điện thoại 8-24 giờ

Camera điện thoại cần cung cấp HTTP/RTSP URL trong `CAMERA_SOURCE` hoặc `CAMERAS_JSON`. Chạy đồng thời tất cả camera đã cấu hình:

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.camera_soak_test --duration-hours 8 --sample-fps 1 --minimum-success-rate 0.95
```

Đổi thành `--duration-hours 24` cho bài test một ngày hoặc thêm `--camera-id front-gate` để chỉ test một camera. Công cụ ghi checkpoint CSV mỗi phút và báo cáo JSON vào `exports/soak-tests`, gồm success rate, chuỗi lỗi liên tiếp dài nhất và số lần reconnect. Đây là công cụ để chạy trên phần cứng thật; phiên phát triển tự động chỉ kiểm thử logic runner, không giả vờ đã hoàn thành bài test 8-24 giờ.

## Đánh giá độ chính xác AI

URFD tải từ cột `Video` là ảnh ghép depth + RGB. Chuẩn hóa 10 video đã tải thành RGB-only trước khi đánh giá:

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.prepare_urfd --source-directory ..\datasets\evaluation\videos\urfd --output-directory ..\datasets\evaluation\videos\urfd\rgb
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-urfd.json --sample-fps 5 --tolerance-seconds 0.5
```

Kết quả calibration và giới hạn diễn giải được ghi tại `docs/urfd-evaluation.md`.

Tập kiểm thử độc lập `06-15` dùng `docs/evaluation-urfd-holdout.json`; kết quả và phân tích lỗi được ghi tại `docs/urfd-holdout-evaluation.md`.

Sao chép `docs/evaluation-manifest.example.json`, sửa đường dẫn video, polygon, threshold và khoảng thời gian kỳ vọng. Sau đó chạy đúng pipeline YOLO → ByteTrack → Behavior → Pose/Temporal Action → Risk:

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-manifest.example.json --sample-fps 5
```

Kết quả `evaluation-report.json` và `evaluation-summary.csv` nằm trong `exports/evaluation`, gồm TP, FP, FN, precision, recall, F1, cảnh báo nhầm/giờ và FPS xử lý. Manifest hỗ trợ threshold riêng từng kịch bản để so sánh cấu hình trước khi áp dụng cho camera thật.

### Hậu kiểm AI khi vận hành

Dashboard mục **Chất lượng AI thực tế** tổng hợp phản hồi `acknowledged`, `resolved` và `false_positive` trong 30 ngày. `precision proxy` là tỷ lệ `resolved` trong số cảnh báo đã được phân loại dứt điểm thành `resolved` hoặc `false_positive`; trạng thái `acknowledged` chỉ tính vào review coverage. Chỉ số này giúp phát hiện camera cần hiệu chỉnh nhưng không thay thế precision/recall từ tập video gán nhãn.

```env
AI_QUALITY_WINDOW_DAYS=30
AI_QUALITY_MIN_LABELED_ALERTS=20
AI_QUALITY_TARGET_PRECISION=0.90
AI_QUALITY_TARGET_REVIEW_COVERAGE=0.80
```

API: `GET /analytics/ai-quality?camera_id=front-gate&days=30`.

### Vùng cấm theo camera

Chọn camera trên dashboard, bấm **Vẽ vùng cấm**, chọn tối thiểu ba điểm quanh khu vực cần bảo vệ, bấm **Hoàn tất** rồi **Lưu vùng cấm**. Tọa độ được chuẩn hóa từ `0` đến `1`, nên vẫn đúng khi đổi độ phân giải camera. Mỗi camera có cấu hình riêng; user chỉ nhìn thấy camera được ACL cấp quyền. `admin` và `operator` được sửa vùng, `viewer` chỉ xem.

Nếu camera chưa có polygon, AI không phát sinh sự kiện xâm nhập vùng cấm cho camera đó. Có thể giữ các phân tích khác như chạy, đứng lâu và mức rủi ro bình thường.

## Authentication

Authentication được bật mặc định. Môi trường development có tài khoản demo `admin` / `123456` và cho phép đăng ký user role `viewer` không cần mã mời. Không sử dụng cấu hình này khi đưa hệ thống lên Internet.

Cấu hình local:

```env
AUTH_ENABLED=true
AUTH_USERNAME=admin
AUTH_PASSWORD=123456
AUTH_PUBLIC_REGISTRATION=true
AUTH_DEFAULT_CAMERA_ACCESS=*
AUTH_COOKIE_SECURE=false
```

Production phải dùng mật khẩu mạnh và mặc định tắt đăng ký công khai:

```env
APP_ENV=production
AUTH_USERNAME=admin
AUTH_PASSWORD=replace-with-a-strong-password
AUTH_SECRET=replace-with-at-least-32-random-characters
AUTH_PUBLIC_REGISTRATION=false
AUTH_DEFAULT_CAMERA_ACCESS=
AUTH_REGISTRATION_CODE=replace-with-a-private-invite-code
AUTH_COOKIE_SECURE=true
```

Admin demo buộc phải đổi `123456` trước khi truy cập camera. Hệ thống từ chối mật khẩu này khi `APP_ENV=production`. `AUTH_REGISTRATION_CODE` là tùy chọn; khi có giá trị, người dùng mới đăng ký bằng mã này và nhận role `viewer`. `AUTH_DEFAULT_CAMERA_ACCESS=*` chỉ phù hợp development; production nên để trống để admin cấp từng camera. Mật khẩu được băm bằng `scrypt` và không lưu plaintext.

Tạo secret ngẫu nhiên:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Khi chạy qua HTTPS, đặt `AUTH_COOKIE_SECURE=true`. Dashboard cung cấp đăng ký, đăng nhập và đăng xuất; video, API và WebSocket đều dùng cùng session cookie HttpOnly.

### Phân quyền

- `admin`: quản lý user, role, camera ACL và khởi động lại camera.
- `operator`: xem camera được cấp, xử lý cảnh báo, lưu báo cáo và dùng công cụ vận hành.
- `viewer`: chỉ xem camera, cảnh báo và báo cáo được cấp quyền.

Admin quản lý role và camera trực tiếp trong mục **Người dùng** trên dashboard. User không có camera sẽ thấy thông báo liên hệ admin thay vì truy cập camera mặc định.

### Firebase Google và Phone OTP

1. Tạo Firebase project và Web App.
2. Bật provider **Google** và **Phone** trong Firebase Authentication.
3. Thêm domain HTTPS của Security AI vào Authorized domains và cấu hình SMS region policy.
4. Điền cấu hình Web App vào `.env`:

```env
FIREBASE_API_KEY=...
FIREBASE_AUTH_DOMAIN=your-app-domain.example.com
FIREBASE_PROJECT_ID=your-project
FIREBASE_AUTH_PROXY_TARGET=https://your-project.firebaseapp.com
FIREBASE_APP_ID=1:...:web:...
FIREBASE_MESSAGING_SENDER_ID=...
```

Khi chạy local trên cổng 8001, dùng `FIREBASE_AUTH_DOMAIN=localhost:8001` và thêm `http://localhost:8001/__/auth/handler` vào **Google Cloud Console → APIs & Services → Credentials → Web client → Authorized redirect URIs**. FastAPI proxy `/__/auth/*` tới `FIREBASE_AUTH_PROXY_TARGET` để Google redirect hoạt động trên trình duyệt chặn third-party storage. Khi deploy, thay `localhost:8001` bằng domain HTTPS thật và thêm `https://<domain>/__/auth/handler` vào OAuth client.

5. Tải service-account JSON, lưu ngoài repository và đặt biến local:

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\secure\firebase-service-account.json"
```

Docker dùng file compose bổ sung:

```powershell
$env:FIREBASE_CREDENTIALS_FILE="C:\secure\firebase-service-account.json"
docker compose -f docker-compose.yml -f docker-compose.firebase.yml up -d --build
```

Phone OTP trên web yêu cầu domain được Firebase cho phép và reCAPTCHA; không dùng `localhost` cho kiểm thử SMS thật. ID token từ Google/Phone được FastAPI xác minh bằng Firebase Admin SDK rồi ánh xạ vào user local role `viewer`.

Khi dùng số test Firebase `+1 650-555-3434`, thêm `US` vào SMS region allowlist trong development vì số này thuộc vùng `US`; giữ `VN` cho số Việt Nam và bỏ `US` khi không còn kiểm thử. Số test không nhận SMS thật mà dùng mã OTP đã cấu hình trong Firebase Console.

## Kênh cảnh báo

Mỗi user tự cấu hình người nhận và mức rủi ro tối thiểu cho từng camera trong mục **Kênh cảnh báo của tôi**. Việc gửi chạy trên worker nền, nên lỗi mạng của Telegram/Twilio/Zalo không chặn pipeline nhận diện camera. Nội dung tin, trạng thái và số lần thử được lưu trong database; worker tự khôi phục tin chưa gửi sau khi server restart và retry lỗi mạng bằng exponential backoff.

```env
NOTIFICATION_MAX_ATTEMPTS=4
NOTIFICATION_RETRY_BASE_SECONDS=5
NOTIFICATION_RETRY_MAX_SECONDS=300
NOTIFICATION_POLL_SECONDS=1
```

### Telegram miễn phí

1. Nhắn [BotFather](https://t.me/BotFather), chạy `/newbot` và lấy bot token.
2. Điền token chỉ ở máy chủ:

```env
NOTIFICATION_ENABLED=true
TELEGRAM_BOT_TOKEN=123456:replace-with-bot-token
```

3. Người nhận mở bot và bấm **Start**. Lấy `chat.id` từ `getUpdates`, sau đó nhập Chat ID trên dashboard:

```powershell
$env:TELEGRAM_BOT_TOKEN="123456:replace-with-bot-token"
Invoke-RestMethod "https://api.telegram.org/bot$env:TELEGRAM_BOT_TOKEN/getUpdates"
```

Không commit hoặc gửi bot token vào chat công khai. API sử dụng phương thức `sendMessage` của [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage).

### SMS qua Twilio

```env
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_FROM_NUMBER=+1...
```

Nhập số người nhận theo E.164, ví dụ `+84901234567`. Twilio trial chỉ gửi tới số đã xác minh và SMS thật có tính phí; xem [Twilio Messages API](https://www.twilio.com/docs/messaging/api/message-resource).

### Zalo Official Account

```env
ZALO_OA_ACCESS_TOKEN=...
```

Người nhận phải tương tác/cho phép Official Account và dashboard cần Zalo UID, không phải số điện thoại. Zalo áp dụng chính sách cửa sổ tương tác, mẫu tin và phí tùy loại tin; xem [Zalo Developers](https://developers.zalo.me/docs/) trước khi dùng production.

Sau khi có domain thật, đặt `PUBLIC_BASE_URL=https://ten-mien-cua-ban` để tin cảnh báo kèm liên kết ảnh sự cố. Khởi động lại FastAPI sau khi đổi `.env`.

## Database

Nếu không cấu hình `DATABASE_URL`, project dùng `security_ai.db` ở thư mục gốc.

PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg2://security_ai:password@localhost:5432/security_ai
```

Schema được tạo tự động, bao gồm user, camera ACL, polygon vùng cấm, subscription cảnh báo, lịch sử gửi và audit log. Database SQLite cũ được bổ sung các cột alert cần thiết khi khởi động mà không xóa dữ liệu hiện có.

### Vòng đời dữ liệu

Admin xem trước và chủ động xóa dữ liệu đã hết thời hạn trong mục **Vận hành hệ thống**. Việc dọn chỉ tác động alert, báo cáo, audit log, lịch sử gửi và file snapshot quá hạn; user, ACL, vùng cấm và cấu hình cảnh báo không bị xóa. Recording vẫn dùng cơ chế retention theo thư mục ngày hiện có.

```env
RECORDING_RETENTION_DAYS=7
SNAPSHOT_RETENTION_DAYS=30
ALERT_RETENTION_DAYS=90
REPORT_RETENTION_DAYS=180
AUDIT_RETENTION_DAYS=365
NOTIFICATION_RETENTION_DAYS=30
```

Đặt một giá trị bằng `0` để bỏ qua loại dữ liệu tương ứng khi chạy cleanup. API dọn dữ liệu yêu cầu role `admin` và thao tác được ghi vào audit log.

## Observability

- `GET /health`: liveness công khai, cho biết trạng thái tổng quát.
- `GET /ready`: readiness kiểm tra database và camera worker đã được cấu hình.
- `GET /admin/operations`: trạng thái chi tiết cho admin, gồm camera, hàng đợi thông báo, database, model và quality gate.
- `GET /metrics`: định dạng Prometheus, gồm HTTP, FPS, camera up, reconnect, alert, notification và hậu kiểm AI.

Development có thể truy cập `/metrics` trực tiếp. Production bắt buộc cấu hình token và Prometheus gửi header `Authorization: Bearer <token>` hoặc `X-Metrics-Token`:

```env
METRICS_ENABLED=true
METRICS_TOKEN=replace-with-a-long-random-token
MODEL_VERSION=yolo11n-coco-v1
MODEL_SHA256=
```

Tên route HTTP dùng template như `/cameras/{camera_id}` thay vì ID thật để tránh tăng số lượng time series. Xem [Prometheus instrumentation practices](https://prometheus.io/docs/practices/instrumentation/) và [Python ASGI integration](https://prometheus.github.io/client_python/exporting/http/asgi/).

## Triển khai Docker và HTTPS

Docker deployment phù hợp camera IP RTSP. Model `ai/yolo11n.pt` được mount vào container và không đưa vào Git. Cấu hình nano là mặc định cho máy CPU; có GPU thì đổi `MODEL_PATH` và volume sang `yolo11m.pt` để ưu tiên độ chính xác.

Cấu hình tối thiểu trong `.env`:

```env
POSTGRES_PASSWORD=replace-with-database-password
AUTH_USERNAME=admin
AUTH_PASSWORD=replace-with-a-strong-password
AUTH_SECRET=replace-with-a-random-secret
METRICS_TOKEN=replace-with-a-long-random-token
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
- `GET /cameras/{camera_id}/zones`
- `PUT /cameras/{camera_id}/zones`
- `GET /cameras/{camera_id}/snapshots`
- `GET /cameras/{camera_id}/recordings/dates`
- `GET /notifications/subscriptions?camera_id=...`
- `PUT /notifications/subscriptions`
- `POST /notifications/test`

Các URL cũ như `/state` và `/video_feed` vẫn trỏ tới camera mặc định.

## API authentication và RBAC

- `POST /auth/login`
- `POST /auth/register`
- `POST /auth/firebase-session`
- `POST /auth/change-password`
- `POST /auth/logout`
- `GET /admin/users`
- `POST /admin/users`
- `PATCH /admin/users/{user_id}`
- `POST /admin/users/{user_id}/reset-password`
- `GET /admin/audit-logs`
- `GET /admin/operations`
- `GET /admin/data-retention`
- `POST /admin/data-retention/run`
- `GET /analytics/ai-quality`
- `PATCH /alerts/{alert_id}/review`

## Kiểm thử

Chạy regression test cho auth, API/RBAC, session, Firebase proxy, bộ nhớ AI, audit log, polygon, outbox cảnh báo và tình huống camera:

```powershell
pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
python -m compileall -q ai backend tests
```

Các tình huống tự động gồm user trái quyền, camera ngoài ACL, người chạy vào vùng cấm, cảnh báo nâng cấp/đóng, polygon lõm, video lặp, mất/kết nối lại camera, ẩn mật khẩu RTSP, hậu kiểm AI, retention và retry cảnh báo sau restart. CI yêu cầu coverage tổng tối thiểu 55% và coverage nhóm `VideoStream + ObjectManager + Event + Decision` tối thiểu 75%. Kết quả hiện tại lần lượt là 59% và 81% với 48 regression test.

Playwright E2E chạy dashboard thật với backend kiểm thử nhẹ, không tải YOLO hay gọi nhà cung cấp bên ngoài:

```powershell
npm ci
npx playwright install chromium
npm run test:e2e
```

Ba luồng E2E kiểm tra đăng nhập, role admin/operator/viewer, vẽ/lưu vùng cấm và cấu hình Telegram. CI cũng chạy Chromium headless cho các luồng này.

## Kiến trúc

```text
Camera USB/RTSP
    -> Camera registry + worker riêng
    -> Shared YOLO inference lock
    -> ByteTrackTracker + Polygon Zone + Behavior
    -> Optional YOLO11 Pose + Temporal Action Recognition
    -> Risk + Alert + AI Security Officer
    -> SQLite/PostgreSQL + Snapshot + Recording + Notification Outbox
    -> Human feedback quality gate + retention policy
    -> FastAPI + RBAC + Camera ACL + WebSocket
    -> Readiness + Prometheus observability
    -> Telegram / Twilio SMS / Zalo OA
    -> Firebase Google/Phone hoặc local password
    -> Caddy HTTPS + PWA
```

WebRTC và Web Push là lớp tiếp theo. Hai tính năng này sẽ sử dụng identity hiện tại và HTTPS để tránh phát video hoặc gửi cảnh báo cho thiết bị chưa đăng nhập.

Checklist trước khi public web nằm tại `docs/production-readiness.md`; thứ tự nâng cấp WebRTC, push notification, Edge AI/MLOps và mobile app nằm tại `docs/modernization-roadmap.md`.
