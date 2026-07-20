# Benchmark model cục bộ

## Mục tiêu

Đo tốc độ suy luận tham khảo trên máy phát triển hiện tại để chọn cấu hình phù hợp cho đồ án chạy bằng CPU. Đây là benchmark hiệu năng, không thay thế precision/recall/F1 trên tập video gán nhãn.

## Phương pháp

- Ngày đo: 2026-07-20.
- Nguồn: 20 frame lấy mẫu từ video thật `ai/recordings/2026-07-16/10-30-08.mp4`.
- Kích thước suy luận: 640 px.
- Thiết bị: CPU, không dùng TensorRT/OpenVINO.
- Pose chạy mỗi hai frame trong bài đo full pipeline.

## Kết quả

| Cấu hình | FPS |
| --- | ---: |
| YOLO11n detection | 10.79 |
| YOLO11n Pose | 9.09 |
| Full pipeline YOLO11n + ByteTrackTracker + Pose/2 frame | 10.18 |
| Full pipeline YOLO11m + ByteTrack + Pose/2 frame | 2.66 |

Video mẫu sinh 20 pose instance trên 20 frame trong bài đo pose độc lập. Full pipeline chạy thành công detection, tracking, behavior, pose-temporal action, event và risk.

YOLO11n full pipeline được đo lại sau khi chuyển sang package `trackers`. Package mới giữ thuật toán ByteTrack nhưng thay API `update_with_detections()` đã deprecated bằng `ByteTrackTracker.update()`. Số liệu YOLO11m là baseline trước migration và cần đo lại nếu chọn profile accuracy.

## Lựa chọn

- Máy sinh viên/CPU: `yolo11n.pt`, `yolo11n-pose.pt`, `POSE_INTERVAL_FRAMES=2`, mục tiêu 7-10 FPS.
- Máy có GPU: benchmark lại `yolo11m.pt`; chỉ nâng model khi FPS và false alarm vẫn đạt quality gate.
- Camera có nhiều người nhỏ/xa: ưu tiên tăng chất lượng dữ liệu, vị trí camera và ánh sáng trước khi tăng model.
- Hành vi phức tạp: so sánh X3D, SlowFast hoặc Video Swin trên cùng dataset, không suy luận năng lực từ FPS của detector.
