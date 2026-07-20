# Đánh giá phát hiện té ngã với URFD

## Phạm vi

- Nguồn dữ liệu: [UR Fall Detection Dataset](https://fenix.ur.edu.pl/~mkepski/ds/uf.html).
- Tập calibration hiện tại: 5 video té ngã và 5 video hoạt động bình thường (ADL), camera 0.
- Video gốc gồm depth ở nửa trái và RGB ở nửa phải. Công cụ `tools.prepare_urfd` cắt luồng RGB thành video 320x240 trước khi đánh giá.
- Sự kiện đánh giá: `person_fall_detected` và `person_lying_still`.
- Pipeline: YOLO11n, ByteTrack, YOLO11n Pose và bộ phân tích hành vi theo thời gian.

## Kết quả calibration

| Chỉ số | Kết quả |
| --- | ---: |
| True positives | 10 |
| False positives | 0 |
| False negatives | 0 |
| Precision | 1.0000 |
| Recall | 1.0000 |
| F1 | 1.0000 |
| Cảnh báo nhầm/giờ | 0.0000 |
| Tốc độ xử lý | 26.01 FPS |

Kết quả được đo ở 5 FPS lấy mẫu trên máy phát triển hiện tại. Đây là kết quả hiệu chỉnh trên 10 clip đã dùng để chọn ngưỡng, không phải độ chính xác tổng quát của hệ thống. Báo cáo đồ án cuối cùng phải dùng thêm tập holdout chưa tham gia hiệu chỉnh và video thực tế từ camera mục tiêu.

## Ngưỡng calibration

- Detection confidence: `0.15`.
- Tỷ lệ bbox nằm ngang: `0.9`.
- Góc trục toàn thân: `50` độ.
- Tốc độ rơi dọc: `0.12` chiều cao khung hình/giây.
- Thời gian xác nhận té: `0.2` giây.
- Thời gian xác nhận nằm bất động: `0.4` giây.
- Ngưỡng tốc độ nằm: `70` đơn vị chuẩn hóa theo chiều rộng tham chiếu `640` px, tương đương `35 px/s` trên video URFD rộng `320` px.
- Khoảng dung sai nhiễu chuyển động: `0.5` giây.

Các giá trị thời gian ngắn chỉ phù hợp với clip URFD ngắn. Khi chạy thật nên bắt đầu với `LYING_DURATION_SECONDS=30` và hiệu chỉnh riêng theo góc đặt, độ phân giải và FPS của từng camera.

## Chạy lại

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.prepare_urfd --source-directory ..\datasets\evaluation\videos\urfd --output-directory ..\datasets\evaluation\videos\urfd\rgb
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-urfd.json --sample-fps 5 --tolerance-seconds 0.5
```

Báo cáo chi tiết được tạo tại `exports/evaluation/evaluation-report.json` và `exports/evaluation/evaluation-summary.csv`.
