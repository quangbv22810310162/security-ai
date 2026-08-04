# Security AI

Hệ thống giám sát camera bằng YOLO, ByteTrackTracker và FastAPI. Pipeline AI chạy nền độc lập với dashboard, hỗ trợ nhiều camera, tự kết nối lại nguồn RTSP và cung cấp PWA cài được lên điện thoại.

## Khả năng hiện tại

- Webcam, video file, HTTP stream và camera IP RTSP.
- Nhiều camera với worker, state, recording và snapshot riêng.
- Dùng chung YOLO model giữa các worker để hạn chế bộ nhớ GPU.
- Detection người, phương tiện, thú nuôi, hành lý và thiết bị; tracking, phân tích hành vi, đánh giá rủi ro và cảnh báo.
- Nhận diện té ngã và nằm bất động theo chuỗi thời gian; chạy được bằng bbox/motion và có thể bật YOLO11 Pose để tăng độ tin cậy về tư thế.
- Phân tích cảnh nâng cao gồm tụ tập đông người, đi ngược chiều, hành lý không người trông coi, dấu hiệu nghi đánh nhau và nghi leo trèo.
- Ghi video theo đoạn, lưu snapshot, tự tạo clip sự cố gồm tối đa 10 giây trước và 15 giây sau cảnh báo, xuất incident report PDF.
- Dashboard realtime, WebSocket và AI Assistant.
- RBAC `admin`, `operator`, `viewer`, camera ACL và WebSocket lọc theo user.
- Đăng ký local, Google Sign-In và phone OTP qua Firebase Authentication.
- Session cookie HttpOnly, rate limit theo IP+tài khoản, thu hồi session khi đổi mật khẩu và bắt đổi mật khẩu tạm.
- Admin tạo tài khoản local, phân quyền camera, khóa/mở user và đặt lại mật khẩu tạm.
- Operator xác nhận cảnh báo đúng/nhầm, ghi nhận sự cố AI bỏ sót, xử lý hoặc mở lại cảnh báo.
- Dashboard hậu kiểm AI tính precision, recall, F1 proxy, cảnh báo nhầm/giờ và thống kê theo từng hành vi.
- Admin hiệu chỉnh confidence và ngưỡng hành vi riêng từng camera ngay trên dashboard; cấu hình được lưu trong database.
- Chống cảnh báo lặp khi tracker đổi ID trong cùng khu vực và khoảng thời gian ngắn.
- Audit log ghi nhận thao tác quản trị tài khoản và xử lý cảnh báo.
- Vùng cấm và vùng nằm an toàn dạng polygon được vẽ trên dashboard, lưu riêng theo từng camera.
- Cảnh báo nền theo từng user/camera và nhiều thiết bị qua Firebase Web Push, Telegram hoặc Zalo OA.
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

Nhiều camera được khai báo bằng JSON một dòng. Mỗi camera có thể dùng confidence, tốc độ, thời gian, hướng di chuyển và các ngưỡng hành vi riêng. Tốc độ chuyển động được quy đổi về khung hình tham chiếu rộng `640` px trước khi so sánh, nên cùng một chuyển động không đổi nhãn chỉ vì camera có độ phân giải khác:

```env
CAMERAS_JSON=[{"id":"front-gate","name":"Cổng chính","source":"rtsp://user:password@192.168.1.100:554/stream1","confidence":0.55,"running_speed_threshold":90,"standing_speed_threshold":6,"standing_duration_seconds":12,"loitering_seconds":18,"fall_confirmation_seconds":0.5,"lying_duration_seconds":30},{"id":"warehouse","name":"Nhà kho","source":"rtsp://user:password@192.168.1.101:554/stream1","confidence":0.65}]
```

ID camera chỉ gồm chữ thường, số, `_` và `-`. Không commit `.env` vì URL RTSP chứa tài khoản camera.

`RUNNING_SPEED_THRESHOLD`, `STANDING_SPEED_THRESHOLD` và `LYING_MAX_SPEED_THRESHOLD` dùng đơn vị pixel/giây đã chuẩn hóa theo `MOTION_REFERENCE_WIDTH=640`. Dashboard vẫn hiển thị thêm tốc độ raw để chẩn đoán. Góc phối cảnh vẫn có thể làm tốc độ biểu kiến khác nhau, vì vậy cần kiểm tra ngưỡng riêng từng camera.

`OBJECT_STATE_TTL_SECONDS=30` tự loại state của tracker không còn xuất hiện, giữ bộ nhớ worker ổn định khi camera chạy nhiều giờ hoặc có nhiều người ra/vào.

### Nhận diện té ngã và nằm bất động

Baseline mặc định kết hợp tỷ lệ bbox, chuyển động rơi theo trục dọc và trạng thái theo thời gian nên vẫn chạy trên CPU mà không cần model thứ hai. Bật pose khi cần giảm nhầm giữa người cúi/ngồi và người nằm:

```env
POSE_ENABLED=true
POSE_MODEL_PATH=yolo11n-pose.pt
POSE_INTERVAL_FRAMES=2
FALL_CONFIRMATION_SECONDS=0.4
FALL_STRONG_DROP_SPEED_THRESHOLD=0.45
FALL_UPRIGHT_TRANSITION_SECONDS=1.0
FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS=0.8
LYING_DURATION_SECONDS=30
LYING_MOTION_GRACE_SECONDS=0.5
ACTION_MISSING_GRACE_SECONDS=1.0
SUPPORT_SURFACE_CONFIDENCE=0.10
SUPPORT_SURFACE_OVERLAP_RATIO=0.30
SUPPORT_SURFACE_CONFIRMATION_SECONDS=0.4
```

`FALL_STRONG_DROP_SPEED_THRESHOLD` mở fallback cho bbox chạm mép dưới khi có cú rơi mạnh. `FALL_UPRIGHT_TRANSITION_SECONDS` và `FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS` ngăn tracker dùng tư thế đứng quá cũ để kết luận người cúi/ngồi là té. Sofa/giường được nhận ở confidence riêng thấp hơn nhưng chỉ được coi là vật đỡ khi đã tồn tại ổn định và overlap đủ lớn; ghế không tự động miễn trừ cú ngã. Tracker chạy tách theo lớp nên sofa/ghế không thể chiếm ID của người.

`ACTION_MISSING_GRACE_SECONDS` giữ trạng thái té/người nằm trong một khoảng ngắn khi YOLO mất detection do che khuất hoặc tư thế nằm ngang; nên giữ trong khoảng `0.5-1.5` giây để tránh tạo đối tượng “ma”. `yolo11n-pose.pt` nhẹ và phù hợp demo/edge hơn SlowFast hoặc Video Swin. Lần chạy đầu, Ultralytics có thể tải model pose nếu file chưa có. Khi deploy offline, tải model trước và đặt đường dẫn cục bộ trong `POSE_MODEL_PATH`.

### Phân tích hành vi nâng cao

Scene analyzer dùng lịch sử ByteTrack và thời gian xác nhận để phát hiện các tình huống nhiều đối tượng. Mỗi camera có thể ghi đè các ngưỡng sau trong `CAMERAS_JSON`:

```env
CROWD_COUNT_THRESHOLD=4
CROWD_CONFIRMATION_SECONDS=3
WRONG_WAY_DIRECTION_X=1
WRONG_WAY_DIRECTION_Y=0
WRONG_WAY_MIN_DISPLACEMENT_RATIO=0.08
WRONG_WAY_CONFIRMATION_SECONDS=1.5
UNATTENDED_OBJECT_SECONDS=20
UNATTENDED_PERSON_DISTANCE_RATIO=0.15
FIGHT_DISTANCE_RATIO=0.12
FIGHT_SPEED_THRESHOLD=80
FIGHT_CONFIRMATION_SECONDS=1.5
CLIMBING_VERTICAL_RATIO=0.08
CLIMBING_CONFIRMATION_SECONDS=1
```

Hướng hợp lệ dùng vector chuẩn hóa theo ảnh: `1,0` là trái sang phải, `-1,0` là phải sang trái, `0,-1` là dưới lên trên. Giữ cả hai giá trị bằng `0` để tắt phát hiện ngược chiều cho camera chưa cấu hình hướng.

Đánh nhau và leo trèo hiện là bộ lọc ứng viên dựa trên khoảng cách, tốc độ, quỹ đạo và polygon nên giao diện luôn ghi **nghi đánh nhau** hoặc **nghi leo trèo**. Chỉ đổi thành kết luận chắc chắn sau khi huấn luyện và đánh giá model temporal trên dataset gán nhãn của môi trường triển khai. YOLO COCO hỗ trợ lớp dao `43`; súng hoặc loại vũ khí riêng cần model tùy chỉnh và cấu hình `GUN_CLASS_IDS`/`WEAPON_CLASS_IDS` tương ứng.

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

Kết quả validation gần nhất ngày 03/08/2026 ở 5 FPS: URFD holdout đạt `precision=1.0000`, `recall=0.9474`, `F1=0.9730`, `0` cảnh báo nhầm; ba video CCTV đi bộ cũng có `0` cảnh báo nhầm. Đây là tập đã dùng để cải tiến, vì vậy báo cáo tổng quát hóa cuối của đồ án vẫn phải chạy trên video chưa từng xem.

Ba video CCTV đi lại thực tế dùng `docs/evaluation-real-world-walking.json`; kết quả cảnh báo nhầm, tracking và profile chuyển động ứng viên được ghi tại `docs/real-world-walking-evaluation.md`.

Sao chép `docs/evaluation-manifest.example.json`, sửa đường dẫn video, polygon, threshold và khoảng thời gian kỳ vọng. Sau đó chạy đúng pipeline YOLO → ByteTrack → Behavior → Pose/Temporal Action → Risk:

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-manifest.example.json --sample-fps 5
```

Kết quả `evaluation-report.json` và `evaluation-summary.csv` nằm trong `exports/evaluation`, gồm TP, FP, FN, precision, recall, F1, cảnh báo nhầm/giờ và FPS xử lý. Manifest hỗ trợ threshold riêng từng kịch bản để so sánh cấu hình trước khi áp dụng cho camera thật.

### Hậu kiểm AI khi vận hành

Dashboard mục **Chất lượng AI thực tế** tổng hợp `true_positive`, `resolved`, `false_positive`, `missed` và review coverage trong 30 ngày. Precision proxy dùng cảnh báo đúng/nhầm; recall proxy dùng cảnh báo đúng và sự cố bỏ sót do người vận hành nhập. F1 proxy kết hợp hai chỉ số trên. Kết quả được tách theo hành vi và có thêm cảnh báo nhầm/giờ. Đây là chỉ số vận hành, không thay thế đánh giá offline trên tập video gán nhãn độc lập.

```env
AI_QUALITY_WINDOW_DAYS=30
AI_QUALITY_MIN_LABELED_ALERTS=20
AI_QUALITY_TARGET_PRECISION=0.90
AI_QUALITY_TARGET_RECALL=0.85
AI_QUALITY_TARGET_REVIEW_COVERAGE=0.80
```

API: `GET /analytics/ai-quality?camera_id=front-gate&days=30`.

### Clip sự cố và chống cảnh báo lặp

Khi tạo hoặc nâng cấp cảnh báo, worker giữ bộ đệm JPEG trong RAM và ghi clip MP4 H.264 vào `ai/incidents/<camera>/<ngày>`. FPS đầu ra được tính theo thời gian thực tế để clip không bị tua nhanh khi máy xử lý AI chậm hơn FPS mục tiêu. Dashboard chỉ hiện liên kết clip sau khi ghi xong.

```env
INCIDENT_CLIP_ENABLED=true
INCIDENT_CLIP_PRE_SECONDS=10
INCIDENT_CLIP_POST_SECONDS=15
INCIDENT_CLIP_RETENTION_DAYS=30
INCIDENT_CLIP_JPEG_QUALITY=80
ALERT_DUPLICATE_COOLDOWN_SECONDS=8
ALERT_DUPLICATE_DISTANCE_PIXELS=160
```

API vận hành: `GET /alerts/{alert_id}/clip`, `PATCH /alerts/{alert_id}/review`, `POST /alerts/missed`.

### Hiệu chỉnh riêng từng camera

Admin mở mục **Hiệu chỉnh AI theo camera**, thay đổi ngưỡng rồi bấm **Lưu và áp dụng**. Worker camera tương ứng được khởi động lại; các camera khác không bị ảnh hưởng. Có thể khôi phục profile từ `.env`/`CAMERAS_JSON` bằng nút **Khôi phục mặc định**.

API: `GET`, `PUT`, `DELETE /cameras/{camera_id}/calibration`.

### Vùng phân tích theo camera

Chọn camera trên dashboard, chọn **Vùng cấm**, **Vùng nằm an toàn** hoặc **Vùng hàng rào / leo trèo**, bấm **Vẽ**, chọn tối thiểu ba điểm, bấm **Hoàn tất** rồi **Lưu**. Tọa độ được chuẩn hóa từ `0` đến `1`, nên vẫn đúng khi đổi độ phân giải camera. Mỗi camera có cấu hình riêng; user chỉ nhìn thấy camera được ACL cấp quyền. `admin` và `operator` được sửa vùng, `viewer` chỉ xem.

`restricted` phát sinh sự kiện xâm nhập vùng cấm. `safe_lying` loại bỏ cảnh báo té/người nằm khi tư thế ngang nằm trong giường, ghế hoặc khu nghỉ hợp lệ. `climb` giới hạn phân tích quỹ đạo đi lên vào đúng hàng rào, cổng hoặc tường cần bảo vệ. Hãy vẽ polygon sát khu vực thực tế để giảm cảnh báo nhầm.

## Authentication

Authentication được bật mặc định nhưng project không còn nhúng mật khẩu quản trị hoặc signing secret. Hãy tạo các giá trị riêng trong `.env` trước khi chạy. Development có thể cho phép đăng ký user role `viewer` không cần mã mời; production phải tắt đăng ký công khai.

Cấu hình local:

```env
AUTH_ENABLED=true
AUTH_USERNAME=admin
AUTH_PASSWORD=<mật-khẩu-cục-bộ-tối-thiểu-10-ký-tự>
AUTH_SECRET=<chuỗi-ngẫu-nhiên-tối-thiểu-32-ký-tự>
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

Production yêu cầu `AUTH_PASSWORD` tối thiểu 12 ký tự, `AUTH_SECRET` và `METRICS_TOKEN` tối thiểu 32 ký tự. `AUTH_REGISTRATION_CODE` là tùy chọn; khi có giá trị, người dùng mới đăng ký bằng mã này và nhận role `viewer`. `AUTH_DEFAULT_CAMERA_ACCESS=*` chỉ phù hợp development; production nên để trống để admin cấp từng camera. Mật khẩu được băm bằng `scrypt` và không lưu plaintext.

Tạo secret ngẫu nhiên:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Khi chạy qua HTTPS, đặt `AUTH_COOKIE_SECURE=true`. Dashboard cung cấp đăng ký, đăng nhập và đăng xuất; video, API và WebSocket đều dùng cùng session cookie HttpOnly.

API áp dụng rate limit toàn cục `600 request/phút/IP`; các route đăng nhập, đăng ký, Firebase session và đổi mật khẩu giới hạn `5 lần/15 phút/IP/route`. Request body mặc định tối đa `1 MiB`, riêng xác thực tối đa `16 KiB`; payload sai Content-Type, thừa field, chứa ký tự điều khiển hoặc vượt giới hạn bị từ chối trước khi vào nghiệp vụ. Có thể chỉnh bằng các biến `API_RATE_LIMIT_*`, `AUTH_RATE_LIMIT_*`, `MAX_REQUEST_BODY_BYTES` và `AUTH_MAX_REQUEST_BODY_BYTES`.

Quét secrets trước khi commit:

```powershell
python scripts/scan_secrets.py
python scripts/scan_secrets.py --history
```

Scanner không in giá trị bí mật, chỉ báo rule, commit, file, dòng và fingerprint SHA-256 rút gọn. Firebase Web API key và VAPID public key là cấu hình client công khai theo thiết kế; service-account JSON, private key, bot token và khóa LLM tuyệt đối chỉ nằm phía server.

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

Phone OTP trên web yêu cầu domain được Firebase cho phép và reCAPTCHA; không dùng `localhost` cho kiểm thử SMS thật. Đăng nhập và đăng ký Google/Phone là hai thao tác tách biệt: đăng nhập không tự tạo user mới, còn đăng ký yêu cầu một tên hiển thị duy nhất rồi tạo user local role `viewer`. ID token luôn được FastAPI xác minh bằng Firebase Admin SDK trước khi tạo session.

Khi dùng số test Firebase `+1 650-555-3434`, thêm `US` vào SMS region allowlist trong development vì số này thuộc vùng `US`; giữ `VN` cho số Việt Nam và bỏ `US` khi không còn kiểm thử. Số test không nhận SMS thật mà dùng mã OTP đã cấu hình trong Firebase Console.

## Trợ lý AI trực tuyến

Project hỗ trợ `ollama`, `groq`, `gemini`, `openai` và chế độ tự động. Với Groq, chatbot mặc định dùng `qwen/qwen3.6-27b` ở chế độ không suy luận để ưu tiên tốc độ, tiếng Việt tự nhiên và hạn chế tự tạo dữ kiện.

```env
LLM_PROVIDER=groq
GROQ_API_KEY=replace-with-groq-key
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_FAST_MODEL=qwen/qwen3.6-27b
GROQ_REASONING_MODEL=qwen/qwen3.6-27b
GROQ_TIMEOUT_SECONDS=30
```

Không commit API key. Khi Groq chưa hoạt động, giữ `LLM_PROVIDER=ollama` để chatbot tiếp tục dùng model cục bộ.

## Kênh cảnh báo

Mỗi user tự cấu hình thiết bị/người nhận và mức rủi ro tối thiểu cho từng camera trong mục **Kênh cảnh báo của tôi**. Việc gửi chạy trên worker nền, nên lỗi mạng của Firebase/Telegram/Zalo không chặn pipeline nhận diện camera. Nội dung tin, trạng thái và số lần thử được lưu trong database; worker tự khôi phục tin chưa gửi sau khi server restart và retry lỗi mạng bằng exponential backoff.

```env
NOTIFICATION_MAX_ATTEMPTS=4
NOTIFICATION_RETRY_BASE_SECONDS=5
NOTIFICATION_RETRY_MAX_SECONDS=300
NOTIFICATION_POLL_SECONDS=1
PUSH_TOKEN_STALE_DAYS=90
```

### Firebase Web Push miễn phí

1. Mở **Firebase Console → Project settings → Cloud Messaging**.
2. Trong **Web Push certificates**, bấm **Generate key pair** và sao chép public key.
3. Bật **Firebase Cloud Messaging API** cho project nếu Firebase yêu cầu.
4. Giữ nguyên cấu hình Firebase Web App và service account đang dùng cho Authentication, sau đó thêm vào `.env`:

```env
FIREBASE_VAPID_PUBLIC_KEY=public-key-tu-web-push-certificates
PUSH_TOKEN_STALE_DAYS=90
```

5. Khởi động lại FastAPI, tải lại dashboard bằng `Ctrl+F5`, chọn camera rồi bấm **Bật** tại **Thông báo Web/App** và cho phép thông báo trong trình duyệt.

Web Push chỉ hoạt động trên `localhost` hoặc website HTTPS. Public VAPID key được phép gửi xuống trình duyệt; service-account JSON và private key chỉ được lưu phía server, không commit vào Git. Mỗi trình duyệt có `device_id` riêng, một user có thể bật nhiều thiết bị cho nhiều camera. API không trả FCM registration token về dashboard; token được làm mới khi thiết bị mở lại hệ thống, tự vô hiệu khi Firebase báo token hỏng và hết hạn sau số ngày cấu hình.

### Telegram miễn phí

1. Nhắn [BotFather](https://t.me/BotFather), chạy `/newbot` và lấy bot token.
2. Điền token chỉ ở máy chủ:

```env
NOTIFICATION_ENABLED=true
TELEGRAM_BOT_TOKEN=<token-lấy-từ-BotFather>
```

3. Người nhận mở bot và bấm **Start**. Lấy `chat.id` từ `getUpdates`, sau đó nhập Chat ID trên dashboard:

```powershell
$token = Read-Host "Dán Telegram bot token"
Invoke-RestMethod "https://api.telegram.org/bot$token/getUpdates"
Remove-Variable token
```

Không commit hoặc gửi bot token vào chat công khai. API sử dụng phương thức `sendMessage` của [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage).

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

Schema được tạo tự động, bao gồm user, camera ACL, polygon vùng cấm, subscription cảnh báo, đăng ký Push đa thiết bị, lịch sử gửi và audit log. Database SQLite cũ được bổ sung các cột alert cần thiết khi khởi động mà không xóa dữ liệu hiện có.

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

## Đưa web lên Internet miễn phí

Với đồ án chạy webcam trên máy Windows, phương án khuyến nghị là giữ FastAPI tại `127.0.0.1:8000` và dùng Cloudflare Tunnel để cấp domain HTTPS. Cách này không cần VPS, IP tĩnh, mở port router hoặc công khai RTSP.

```powershell
.\scripts\start_public_backend.ps1
```

Trong PowerShell thứ hai, kiểm tra cài đặt hoặc tạo URL thử nghiệm ngẫu nhiên:

```powershell
.\scripts\cloudflare_tunnel.ps1 -Mode check
.\scripts\cloudflare_tunnel.ps1 -Mode quick
```

Quy trình trỏ domain, cài tunnel dạng Windows service và cấu hình Firebase Google/Phone nằm tại [docs/cloudflare-tunnel.md](docs/cloudflare-tunnel.md). Không lưu token tunnel trong `.env` hoặc Git.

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
- `GET /push/config`
- `GET /push/subscriptions?camera_id=...`
- `POST /push/subscriptions`
- `DELETE /push/subscriptions`
- `POST /push/test`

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

`POST /auth/firebase-session` nhận `mode=login|register`. Chế độ `login` chỉ chấp nhận Firebase UID đã liên kết; chế độ `register` chỉ tạo tài khoản mới và bắt buộc `display_name` duy nhất. User cũ được tự động điền tên hiển thị từ username khi database migration chạy.

## Kiểm thử

Chạy regression test cho auth, API/RBAC, session, Firebase proxy, bộ nhớ AI, audit log, polygon, outbox cảnh báo và tình huống camera:

```powershell
pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
python -m compileall -q ai tests
```

Các tình huống tự động gồm user trái quyền, camera ngoài ACL, đăng nhập/đăng ký Firebase tách biệt, tên hiển thị duy nhất, người chạy vào vùng cấm, chuẩn hóa tốc độ đa độ phân giải, dọn tracker hết hạn, vùng nằm an toàn, vật đỡ sofa/giường, bbox sát mép, tracker tách lớp, vùng leo trèo, đám đông, ngược chiều, hành lý không người trông coi, nghi đánh nhau, nhận diện dao, migration polygon cũ, cảnh báo nâng cấp/đóng, chống lặp khi tracker đổi ID, clip trước/sau sự cố, hiệu chỉnh camera, precision/recall/F1 theo hành vi, polygon lõm, video lặp, mất/kết nối lại camera, ẩn mật khẩu RTSP, Firebase Push đa thiết bị, retention, retry cảnh báo, rate limit, payload quá lớn/chunked, CSRF Origin và secret redaction. Validation gần nhất đạt `121` regression test, `7` Playwright E2E và coverage tổng `68%`.

Playwright E2E chạy dashboard thật với backend kiểm thử nhẹ, không tải YOLO hay gọi nhà cung cấp bên ngoài:

```powershell
npm ci
npx playwright install chromium
npm run test:e2e
```

Bảy luồng E2E kiểm tra đăng nhập, role admin/operator/viewer, vẽ/lưu ba loại vùng, cấu hình Telegram/Web Push, hiệu chỉnh camera, ghi nhận sự cố bỏ sót, giao diện mobile và hiển thị cảnh báo té ngã Critical. CI cũng chạy Chromium headless cho các luồng này.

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
    -> Firebase Web Push / Telegram / Zalo OA
    -> Firebase Google/Phone hoặc local password
    -> Caddy HTTPS + PWA
```

Web Push đã dùng identity, camera ACL và HTTPS/PWA hiện tại. WebRTC là lớp tiếp theo để giảm độ trễ và băng thông khi xem camera qua Internet.

Checklist trước khi public web nằm tại `docs/production-readiness.md`; thứ tự nâng cấp WebRTC, push notification, Edge AI/MLOps và mobile app nằm tại `docs/modernization-roadmap.md`.
