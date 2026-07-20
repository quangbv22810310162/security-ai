# Lộ trình hiện đại hóa Security AI

## Đã có trong phiên bản hiện tại

- Multi-camera AI worker, reconnect, threshold và polygon riêng từng camera.
- Human-in-the-loop cho vòng đời cảnh báo và precision proxy theo phản hồi thật.
- RBAC, camera ACL, Firebase identity, audit log và session HttpOnly.
- Notification outbox bền vững cho Telegram, SMS và Zalo.
- Readiness, Prometheus metrics, model inventory và trang vận hành admin.
- Data retention có preview, cleanup an toàn và audit thao tác.
- Offline evaluation, soak-test runner, regression test và Playwright E2E.
- Temporal fall/lying detection với bbox fallback, YOLO11 Pose tùy chọn và cảnh báo Critical.

## P1 - Trước khi public domain

1. Thu hồi Firebase service-account từng bị lộ và tạo key mới trong secret manager.
2. Chạy camera thật 8-24 giờ, lưu báo cáo soak test và hiệu chỉnh threshold theo camera.
3. Gán nhãn bộ video riêng của đề tài, đặt quality gate precision/recall/F1 và false alarm/giờ.
4. Backup PostgreSQL tự động, thử restore và cấu hình cảnh báo từ `/metrics`.
5. Kiểm tra OWASP, dependency scan, rate-limit qua reverse proxy và penetration test RBAC/ACL.

## P2 - Trải nghiệm web hiện đại

1. Thay MJPEG bằng WebRTC hoặc LL-HLS để giảm băng thông và độ trễ khi xem qua Internet.
2. Thêm Web Push/FCM với deep-link trực tiếp tới camera và cảnh báo cần xử lý.
3. Chuyển snapshot/recording sang object storage, mã hóa và signed URL ngắn hạn.
4. Bổ sung trang lịch sử thông báo, tìm kiếm sự cố và biểu đồ xu hướng theo thời gian.
5. Hỗ trợ export/import cấu hình camera, vùng cấm và threshold có version.

## P3 - Edge AI và MLOps

1. Export model sang ONNX/TensorRT/OpenVINO tùy phần cứng, benchmark độ chính xác và FPS trước khi đổi runtime.
2. Tách model chuyên biệt cho lửa/khói/vũ khí; không gán nhãn năng lực mà COCO model không có.
3. So sánh baseline pose-temporal với X3D/SlowFast/Video Swin trên cùng dataset trước khi chọn model hành động phức tạp.
4. Lưu model version, SHA-256, dataset version và kết quả evaluation cho mỗi lần phát hành.
5. Theo dõi drift theo camera, điều kiện sáng và khung giờ; yêu cầu người vận hành duyệt mẫu có rủi ro cao.
6. Dùng canary rollout và rollback khi model mới làm tăng báo động nhầm.

## P4 - Mobile app

1. Giữ FastAPI/Firebase/RBAC làm backend chung, không cho app truy cập RTSP trực tiếp.
2. Dùng Flutter hoặc React Native sau khi luồng PWA và push notification đã ổn định.
3. Lưu token trong Keychain/Keystore, hỗ trợ biometric unlock và remote session revoke.
4. Chỉ tải live stream khi người dùng mở camera; ưu tiên thumbnail/snapshot cho danh sách.

Không coi precision proxy trên production là precision thật. Chỉ phát hành model khi kết quả offline từ dữ liệu gán nhãn và hậu kiểm thực tế cùng đạt ngưỡng đã thống nhất.
