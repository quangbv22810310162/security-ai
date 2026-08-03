# Đánh giá video đi lại thực tế

## Kết quả pipeline hiện tại - 03/08/2026

Profile production dùng ngưỡng đứng lâu 30 giây, tracker tách theo lớp và cổng xác nhận cú rơi theo thời gian. Trên cả ba video đi bộ: `0` cảnh báo chạy nhầm, `0` cảnh báo đứng lâu nhầm, `0` cảnh báo té/người nằm nhầm; tổng false positive và false positive/giờ đều bằng `0`. Tốc độ xử lý đo được `16,17 FPS`, vẫn cao hơn mục tiêu realtime 10 FPS trên máy kiểm thử.

Tập này chỉ có mẫu âm nên precision/recall/F1 bằng `0` theo quy ước của công cụ; chỉ số cần đọc là false positive bằng `0`.

## Dữ liệu

- Ngày đánh giá: 2026-07-20.
- Bối cảnh: camera CCTV góc cao trong cửa hàng, nhiều người, có che khuất và thay đổi kích thước theo phối cảnh.
- Nhãn kịch bản: không có té ngã, nằm bất động, chạy, đứng lâu bất thường hoặc xâm nhập vùng cấm.

| Video | Độ phân giải | FPS nguồn | Số frame | Thời lượng OpenCV |
| --- | ---: | ---: | ---: | ---: |
| `real-walk-01.mp4` | 1560×720 | 26,124 | 620 | 23,733 giây |
| `real-walk-02.mp4` | 1560×720 | 30,000 | 940 | 31,333 giây |
| `real-walk-03.mp4` | 1560×720 | 18,724 | 434 | 23,178 giây |

Tổng thời lượng đọc được là khoảng 78,24 giây. Video 01 và 03 không đủ 30 giây theo metadata OpenCV; video 03 không seek được mẫu sát cuối nhưng vẫn đọc tuần tự trong bộ đánh giá.

## Baseline trước chuẩn hóa

Profile cũ dùng tốc độ raw theo độ phân giải nguồn: confidence `0.6`, chạy `100 px/s`, đứng lâu `10 giây`, pose bật và lấy mẫu `5 FPS`.

| Video | Chạy nhầm | Đứng lâu nhầm | Té/người nằm nhầm |
| --- | ---: | ---: | ---: |
| `real-walk-01.mp4` | 7 | 0 | 0 |
| `real-walk-02.mp4` | 3 | 2 | 0 |
| `real-walk-03.mp4` | 2 | 0 | 0 |
| **Tổng** | **12** | **2** | **0** |

- Tổng false positive: `14`.
- Tốc độ xử lý: `26,29 FPS`, cao hơn mục tiêu realtime 10 FPS của cấu hình hiện tại.
- Không có cảnh báo té ngã hoặc nằm bất động nhầm ở profile confidence `0.6`.
- Precision, recall và F1 bằng `0` trong báo cáo máy vì tập chỉ có mẫu âm, không có true positive để tính. Chỉ số phù hợp cho tập này là số false positive và false positive/giờ.

## Kết quả sau chuẩn hóa

Tốc độ mới được quy đổi về khung hình tham chiếu rộng `640` px trước khi so sánh ngưỡng. Giữ nguyên confidence `0.6`, ngưỡng chạy `100` và đứng lâu `10 giây`:

| Video | Chạy nhầm | Đứng lâu nhầm | Té/người nằm nhầm |
| --- | ---: | ---: | ---: |
| `real-walk-01.mp4` | 0 | 0 | 0 |
| `real-walk-02.mp4` | 0 | 3 | 0 |
| `real-walk-03.mp4` | 0 | 0 | 0 |
| **Tổng** | **0** | **3** | **0** |

Chuẩn hóa loại toàn bộ 12 cảnh báo chạy nhầm mà không cần tăng ngưỡng chạy. Ba cảnh báo còn lại đều thuộc cùng một nhân viên đứng tại quầy; cấu hình riêng camera với `standing_duration_seconds=30` loại các cảnh báo này trên tập hiện tại.

## Chẩn đoán detection và tracking

| Video | Frame có người | Người trung bình/frame | Người tối đa | Track ID | Track ≥5 frame | Track <5 frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `real-walk-01.mp4` | 93,55% | 1,750 | 4 | 8 | 5 | 3 |
| `real-walk-02.mp4` | 84,08% | 1,943 | 4 | 9 | 8 | 1 |
| `real-walk-03.mp4` | 55,96% | 0,734 | 2 | 4 | 4 | 0 |

Video 03 có tỷ lệ frame phát hiện người thấp, cần gán nhãn bbox từng frame trước khi kết luận đây là miss detection. Số track ID cũng chưa thể quy đổi thành ID switch vì mỗi video có nhiều người ra/vào và chưa có nhãn định danh.

Median tốc độ raw của người đi bộ lên tới `103,47 px/s` ở video 01, nhưng sau quy đổi từ chiều rộng `1560` về `640` chỉ còn khoảng `42,45` đơn vị chuẩn hóa. Chuẩn hóa xử lý được khác biệt độ phân giải; phối cảnh vẫn cần cấu hình hoặc hiệu chỉnh riêng theo camera.

## So sánh profile

| Profile | False positive | Loại cảnh báo | FPS xử lý | Kết luận |
| --- | ---: | --- | ---: | --- |
| Raw cũ: confidence `0.6`, chạy `100`, đứng `10s` | 14 | 12 chạy, 2 đứng lâu | 26,29 | Phụ thuộc độ phân giải |
| Chuẩn hóa 640 px, chạy `100`, đứng `10s` | 3 | 3 đứng lâu | 27,96 | Hết cảnh báo chạy nhầm |
| Chuẩn hóa 640 px, chạy `100`, đứng `30s` | 0 | Không có | 28,02 | Profile ứng viên cho camera này |

Profile đứng lâu 30 giây chỉ được hiệu chỉnh trên ba video này nên chưa áp dụng làm mặc định toàn hệ thống. Cần kiểm tra trên video có người chạy thật và người đứng lâu thật để chắc chắn không làm giảm recall.

## Kết luận và bước tiếp theo

- Bộ té/ngã đang ổn định trên ba video CCTV bình thường khi giữ confidence `0.6`.
- Giữ `running_speed_threshold=100`; với góc quay này có thể thử riêng `standing_duration_seconds=30`.
- Cần bổ sung ít nhất một clip chạy thật, một clip đứng yên 45–60 giây, một clip hai người đi cắt nhau và một clip che khuất để đo recall cùng độ ổn định ID.
- Muốn tính detection recall, MOTA hoặc IDF1 phải gán nhãn bbox và identity theo frame; ba video chưa có nhãn này chỉ đủ đánh giá cảnh báo nhầm và tốc độ.

## Chạy lại

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-real-world-walking.json --sample-fps 5 --tolerance-seconds 0.5 --output-directory ..\exports\evaluation\real-world-walking-normalized
```

Báo cáo máy nằm tại `exports/evaluation/real-world-walking-normalized/evaluation-report.json`; chẩn đoán tracking nằm tại `exports/evaluation/real-world-walking/tracking-diagnostics.json`.
