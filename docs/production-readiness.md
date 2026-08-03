# Production Readiness

## Đã hoàn thành

- Local password, Google Sign-In và Phone OTP cùng ánh xạ user local.
- RBAC `admin`, `operator`, `viewer` và ACL theo từng camera.
- Admin tạo user, khóa/mở tài khoản, đổi role, cấp camera và reset mật khẩu tạm.
- Operator xử lý vòng đời cảnh báo; admin xem audit log thay đổi user và cảnh báo.
- Session HttpOnly, mật khẩu `scrypt`, rate limit toàn API, auth `5 lần/15 phút` và thu hồi session sau đổi/reset mật khẩu.
- Giới hạn payload kể cả request chunked, JSON Content-Type, kiểm tra Origin, security headers và Pydantic từ chối field thừa/ký tự điều khiển.
- CI quét secret không lộ giá trị; lần audit ngày 03/08/2026 không phát hiện credential trong cây hiện tại hoặc lịch sử Git.
- Firebase proxy loại session cookie nội bộ trước khi gọi upstream; Docker chỉ publish API trên `127.0.0.1`.
- Dữ liệu alert/report tách theo camera; snapshot, recording và WebSocket áp dụng cùng ACL.
- Bộ nhớ trợ lý AI tách theo user/camera và giới hạn số hội thoại lưu trong RAM.
- SQLite cho local, PostgreSQL + Caddy HTTPS cho production.
- Hậu kiểm human-in-the-loop, quality gate theo camera và model inventory.
- Readiness, Prometheus metrics, trạng thái hàng đợi cảnh báo và database latency.
- Chính sách retention có preview, dọn thủ công và audit log cho dữ liệu nhạy cảm.
- Regression test cho auth, session, Firebase proxy, AI memory và dữ liệu camera.
- Nhận diện té ngã/nằm bất động theo thời gian, có bbox fallback và YOLO11 Pose tùy chọn.
- Scene analytics có thời gian xác nhận cho đám đông, ngược chiều, hành lý không người trông coi, nghi đánh nhau và nghi leo trèo.
- Firebase Web Push đa thiết bị theo user/camera, token ẩn khỏi API và tự vô hiệu token hỏng.

## Bắt buộc trước khi public web

1. Thu hồi service-account key đã từng bị chia sẻ và tạo key mới chỉ lưu trong secret manager.
2. Chọn domain HTTPS thật; thêm domain vào Firebase Authorized domains.
3. Thêm `https://<domain>/__/auth/handler` vào OAuth Web client Authorized redirect URIs.
4. Bật billing/quota phù hợp nếu gửi SMS OTP thật; giữ test phone cho môi trường staging.
5. Đặt `APP_ENV=production`, secret mạnh, tắt public registration và bỏ mật khẩu demo.
6. Dùng PostgreSQL managed, backup tự động và diễn tập restore.
7. Chuyển recording/snapshot sang object storage có lifecycle, mã hóa và signed URL.
8. Kết nối `/metrics` với Prometheus/Grafana, thêm centralized logs và cảnh báo downtime.
9. Kiểm thử tải với số camera thực tế; một camera AI worker cần ngân sách CPU/GPU riêng.
10. Xác định chính sách lưu video, quyền riêng tư, đồng ý ghi hình và thời hạn xóa dữ liệu.
11. Khi scale nhiều process/host, chuyển rate limiter từ RAM sang Redis để giới hạn dùng chung.
12. Bật MFA cho quản trị viên, mã hóa snapshot/recording và chuyển secret production sang secret manager.

## Cổng chất lượng AI

- Tạo tập validation từ đúng góc camera, ánh sáng và môi trường triển khai.
- Tách riêng video đứng dậy, ngồi xuống, cúi người và nằm chủ động để đo false positive của té ngã.
- Đo precision, recall, false alarm theo từng loại sự cố; không đánh giá chỉ bằng video demo.
- Tách model phát hiện súng/cháy/khói nếu cần; COCO YOLO mặc định chỉ cung cấp lớp dao và không bao phủ đầy đủ vũ khí.
- Gán nhãn riêng đánh nhau, leo trèo, ngược chiều, đám đông và hành lý bỏ quên; đo từng loại sự kiện thay vì dùng chung kết quả té ngã.
- Khai báo `MODEL_VERSION`, `MODEL_SHA256`, version dataset và có quy trình rollback model.
- Theo dõi precision proxy và review coverage hằng ngày; vẫn đánh giá offline trên dữ liệu gán nhãn.
- Chỉ tự động hóa hành động nguy hiểm khi đã có human-in-the-loop và nhật ký quyết định.

## Hướng app mobile

- Giai đoạn đầu dùng PWA hiện tại để xác nhận UX và luồng thông báo.
- App native nên dùng cùng Firebase identity và API RBAC hiện tại, không kết nối trực tiếp RTSP.
- Chuyển live view sang WebRTC/HLS gateway; API hiện tại chỉ phù hợp MJPEG trên mạng nhỏ.
- Dùng Firebase Cloud Messaging/APNs cho push alert và deep-link vào camera/sự cố.
- Lưu token bằng Keychain/Keystore, hỗ trợ biometric unlock và remote session revoke.

## Điều kiện phát hành

Chỉ phát hành khi CI xanh, backup/restore đã thử, OAuth và OTP chạy trên staging domain, camera mất mạng tự phục hồi, phân quyền được penetration test và model đạt ngưỡng false alarm đã thống nhất.
