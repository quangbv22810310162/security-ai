# Đưa Security AI lên web bằng Cloudflare Tunnel

Phương án này phù hợp đồ án sinh viên: AI, webcam và dữ liệu vẫn chạy trên máy Windows hiện tại; Cloudflare tạo kết nối đi ra ngoài nên không cần VPS, IP tĩnh, mở cổng router hay công khai RTSP.

## Kiến trúc

```text
Trình duyệt người dùng
        |
        v
Cloudflare HTTPS + tên miền
        |
        v
cloudflared trên máy Windows
        |
        v
FastAPI 127.0.0.1:8000
        |
        +-- Webcam/IP Camera nội bộ
        +-- AI + SQLite/PostgreSQL
```

Máy Windows phải được bật và có Internet thì website mới hoạt động. Hãy tắt chế độ Sleep khi cần giám sát liên tục.

## 1. Chuẩn bị cấu hình production

Đổi các giá trị sau trong `.env`. Không dùng mật khẩu mặc định hoặc mật khẩu đã từng chia sẻ khi public web.

```env
APP_ENV=production
AUTH_USERNAME=admin
AUTH_PASSWORD=mot-mat-khau-manh-moi
AUTH_SECRET=chuoi-ngau-nhien-it-nhat-32-ky-tu
AUTH_COOKIE_SECURE=true
TRUST_PROXY_HEADERS=true
AUTH_PUBLIC_REGISTRATION=false
PUBLIC_BASE_URL=https://security.example.com

FIREBASE_AUTH_DOMAIN=security.example.com
FIREBASE_AUTH_PROXY_TARGET=https://security-ai-98e1c.firebaseapp.com
```

Giữ API key, Firebase service account, Telegram token và Groq key trong `.env` hoặc thư mục `secrets`; không đưa chúng vào Git. Token cài Cloudflare Tunnel cũng không lưu trong repository.

## 2. Chạy backend an toàn trên localhost

Từ thư mục gốc của project:

```powershell
.\scripts\start_public_backend.ps1
```

Script ép các thiết lập production quan trọng và chỉ bind FastAPI vào `127.0.0.1:8000`. Nếu mật khẩu hoặc secret không an toàn, ứng dụng phải dừng thay vì public web.

Nếu `cloudflared` chạy trong Docker Desktop còn FastAPI cần dùng webcam Windows, chạy backend bằng:

```powershell
.\scripts\start_public_backend.ps1 -ListenAddress 0.0.0.0
```

Trong Cloudflare Published application, đặt Service URL là `http://host.docker.internal:8000`. Không chạy API trong Linux container khi `CAMERA_SOURCE=0`, vì Docker Desktop không cung cấp webcam Windows dưới dạng `/dev/video0`.

Mở PowerShell thứ hai để kiểm tra:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/health
```

### Kiểm tra webcam Windows

Khi `CAMERA_SOURCE=0`, camera được đọc bởi backend Windows, không phải bởi trình duyệt của người đang mở website. Đặt `CAMERA_WEBCAM_BACKEND=auto` để hệ thống tự thử DirectShow, MSMF và backend mặc định.

Nếu `/health` báo `offline_count: 1`:

1. Mở nắp che camera vật lý trên laptop. Với Lenovo IdeaPad Gaming 3, thanh trượt nằm cạnh mắt camera ở viền trên màn hình.
2. Mở ứng dụng **Camera** của Windows. Nếu ứng dụng này cũng không có hình, cần xử lý shutter hoặc driver trước; website không thể khắc phục lỗi phần cứng đó.
3. Đóng Discord, Teams, Zoom, OBS và các ứng dụng có thể đang giữ camera.
4. Bật **Settings → Privacy & security → Camera → Let desktop apps access your camera**.
5. Cài lại driver camera đúng model từ Lenovo Support nếu Device Manager chỉ nhận `USB Video Device` nhưng không trả được hình.
6. Khởi động lại backend sau khi camera hoạt động trong ứng dụng Camera.

## 3. Thử miễn phí khi chưa có domain

1. Tải `cloudflared.exe` từ trang Downloads chính thức của Cloudflare.
2. Ưu tiên cài bản MSI 64-bit. Executable mặc định nằm tại `C:\Program Files (x86)\cloudflared\cloudflared.exe`; script cũng hỗ trợ file đặt trong `PATH` hoặc `D:\Project\cloudflared`.
3. Chạy:

```powershell
.\scripts\cloudflare_tunnel.ps1 -Mode quick
```

Cloudflare sẽ in một URL ngẫu nhiên dạng `https://...trycloudflare.com`. Quick Tunnel chỉ dùng kiểm thử, URL thay đổi sau mỗi lần chạy và có giới hạn dịch vụ. Đăng nhập Google/Phone không phù hợp với URL ngẫu nhiên vì Firebase yêu cầu hostname được cấp quyền trước.

## 4. Trỏ tên miền thật

1. Mua hoặc dùng một domain sẵn có, thêm domain vào Cloudflare và đổi nameserver theo hướng dẫn của Cloudflare.
2. Mở Cloudflare Dashboard, vào **Networking → Tunnels → Create tunnel**.
3. Chọn Windows và chạy lệnh cài connector mà Cloudflare cung cấp trong PowerShell mở bằng quyền Administrator. Lệnh chứa token bí mật; không chụp màn hình, gửi qua chat hay lưu vào `.env`.
4. Trong tunnel, thêm **Published application**:
   - Subdomain: `security` hoặc `camera`.
   - Domain: domain của bạn.
   - Type: `HTTP`.
   - Service URL: `http://localhost:8000`.
5. Lưu cấu hình. Cloudflare tự tạo DNS route và cấp HTTPS cho hostname công khai.

Kiểm tra connector:

```powershell
Get-Service cloudflared
Invoke-WebRequest https://security.example.com/health
```

Không mở cổng `8000`, `80`, `443` hoặc RTSP trên router cho phương án này.

## 5. Cấu hình Firebase sau khi có hostname

Trong Firebase Authentication:

1. Thêm `security.example.com` vào **Authorized domains**. Chỉ nhập hostname, không nhập `https://` hay đường dẫn.
2. Giữ Google và Phone provider ở trạng thái Enabled.
3. Trong OAuth Web Client của Google Cloud, thêm redirect URI:

```text
https://security.example.com/__/auth/handler
```

4. Đặt `FIREBASE_AUTH_DOMAIN=security.example.com` và `PUBLIC_BASE_URL=https://security.example.com` trong `.env`, rồi khởi động lại FastAPI.
5. Phone OTP thật cần Firebase Phone provider, SMS region policy phù hợp và reCAPTCHA chạy trên hostname đã cấp quyền.

Project đã proxy `/__/auth/*` tới `FIREBASE_AUTH_PROXY_TARGET`, vì vậy Google redirect có thể quay lại cùng domain của Security AI.

## 6. Checklist nghiệm thu

- `https://<domain>/health` trả HTTP 200.
- Dashboard yêu cầu đăng nhập và cookie chỉ gửi qua HTTPS.
- Tài khoản admin đã đổi mật khẩu mặc định.
- Google đăng nhập quay lại dashboard đúng domain.
- Phone OTP hiển thị reCAPTCHA và xác minh được trên domain đã cấp quyền.
- Luồng camera, WebSocket, ảnh sự cố và bản ghi tải được từ bên ngoài mạng nhà.
- Web Push và Telegram nhận cảnh báo tiếng Việt có liên kết HTTPS đúng domain.
- Máy Windows không Sleep và dịch vụ `cloudflared` tự khởi động lại sau reboot.

## 7. Khi nào nên dùng VPS

Cloudflare Tunnel trên máy cá nhân là đủ cho demo và đồ án. Chỉ chuyển sang VPS hoặc máy edge riêng khi cần chạy 24/7, nhiều camera, nhiều người xem đồng thời hoặc không thể để máy cá nhân bật liên tục. Webcam cắm vào máy cá nhân vẫn phải được xử lý tại máy đó; VPS không tự truy cập được webcam nội bộ.
