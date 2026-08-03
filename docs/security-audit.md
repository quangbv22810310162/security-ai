# Security Audit

Ngày đánh giá: 03/08/2026

Phạm vi: FastAPI, xác thực local/Firebase, WebSocket, dashboard, notification providers, database repositories, Docker, CI, dependency Python/Node và toàn bộ lịch sử Git hiện có.

## Kết quả đã xử lý

| Mức độ | Vấn đề | Trạng thái |
|---|---|---|
| Cao | Chưa có rate limit đồng nhất trên API, Firebase session và WebSocket | Đã xử lý bằng sliding-window theo IP; auth `5 lần/900 giây`, toàn API `600 lần/60 giây` |
| Cao | Firebase auth proxy có thể chuyển tiếp cookie phiên `security_ai_session` ra upstream | Đã lọc cookie ứng dụng trước khi proxy |
| Cao | Code và tài liệu chứa mật khẩu/secret development mặc định | Đã bỏ fallback; production dừng khởi động nếu password/secret/token không đủ mạnh |
| Trung bình | Request body chưa có giới hạn chung, đặc biệt khi dùng chunked transfer | Đã giới hạn `1 MiB`, auth `16 KiB`, kiểm tra cả kích thước thực tế |
| Trung bình | Nhiều request model cho phép field thừa hoặc string không giới hạn | Đã chuyển sang model `extra=forbid`, giới hạn độ dài, enum/pattern và chuẩn hóa Unicode |
| Trung bình | Có thể gửi mutation từ Origin khác hoặc Content-Type sai | Đã kiểm tra Origin và chỉ nhận JSON khi request có body |
| Trung bình | Một số endpoint legacy chưa siết filename/date/limit | Đã thêm pattern, giới hạn và kiểm tra canonical filename |
| Trung bình | Docker publish API trên mọi network interface | Đã bind `127.0.0.1:8000`, Caddy vẫn dùng mạng Docker nội bộ |
| Thấp | Response validation có thể phản chiếu input nhạy cảm | Đã dùng error handler chỉ trả location/message/type, không trả input |
| Thấp | Thiếu security headers khi bỏ qua Caddy | Đã thêm HSTS production, nosniff, deny frame, referrer/permissions policy và CSP cơ bản |

## Kết quả quét

- `python scripts/scan_secrets.py --history`: không phát hiện private key, service-account JSON, API key/token theo mẫu mạnh hoặc file credential đã commit.
- `pip-audit -r requirements.txt`: không có CVE đã biết tại thời điểm đánh giá.
- `npm audit --audit-level=moderate`: không có CVE đã biết tại thời điểm đánh giá.
- Repository dùng SQLAlchemy expression/bound parameters; audit không thấy SQL ghép trực tiếp từ input người dùng.
- Dashboard escape dữ liệu động trước các HTML sink quan trọng; push registration token không được trả lại frontend.

Kết quả quét dependency chỉ phản ánh cơ sở dữ liệu lỗ hổng tại ngày chạy, không chứng minh hệ thống không có lỗ hổng zero-day.

## Rủi ro còn tồn tại

### Nghiêm trọng — cần thao tác ngoài code

Firebase service-account private key đã từng bị chia sẻ ngoài repository. Key đó phải được thu hồi trong Google Cloud IAM/Firebase và tạo key mới. Việc key không xuất hiện trong Git không làm key cũ an toàn trở lại.

### Cao

1. Rate limiter hiện lưu trong RAM của từng process. Cấu hình hiện tại một API process được bảo vệ, nhưng triển khai nhiều worker/máy cần Redis hoặc API gateway để không thể chia nhỏ request giữa các instance.
2. Local admin chưa có MFA. Nên ưu tiên Firebase Google có MFA hoặc TOTP/WebAuthn cho tài khoản quản trị.
3. `.env`, snapshot, recording và database chưa được mã hóa ở tầng ứng dụng. Cần Windows ACL/Docker secrets trước mắt và encrypted volume/object storage khi triển khai thật.
4. Chưa có penetration test động từ bên ngoài domain production và chưa diễn tập khôi phục sau mất database/secret.

### Trung bình

1. `requirements.txt` chưa khóa toàn bộ phiên bản và hash, nên vẫn có rủi ro supply-chain/reproducibility dù audit CVE hiện tại sạch.
2. CSP hiện chỉ khóa frame/base/object vì dashboard vẫn dùng JavaScript inline và Firebase dynamic import. Muốn CSP nghiêm ngặt cần tách JS/CSS ra file và dùng nonce/hash.
3. Chưa có cơ chế tự động luân chuyển Firebase, Telegram, Zalo và LLM keys; thao tác rotate vẫn thủ công.
4. Video/ảnh cảnh báo được cấp quyền qua session nhưng chưa dùng signed URL ngắn hạn khi chuyển sang object storage.
5. Chưa có WAF rule riêng cho bot, quốc gia, ASN hoặc reputation; có thể bổ sung trong Cloudflare sau khi quan sát traffic thật.

### Thấp

1. Firebase Web API key và VAPID public key xuất hiện ở frontend theo yêu cầu của Firebase Web SDK. Đây không phải private credential, nhưng vẫn phải giới hạn API/referrer trong Google Cloud và không nhầm với service-account key.
2. Một số lỗi nội bộ vẫn ghi qua `print`; nên chuyển sang structured logging có redaction và correlation ID.

## Lệnh kiểm tra lại

```powershell
python scripts/scan_secrets.py --history
python -m pip_audit -r requirements.txt --progress-spinner off
npm audit --audit-level=moderate
python -m unittest discover -s tests -v
python -m compileall -q ai scripts tests
docker compose config --quiet
```
