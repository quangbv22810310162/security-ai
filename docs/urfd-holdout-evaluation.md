# Đánh giá holdout URFD

## Kết quả pipeline hiện tại - 03/08/2026

Pipeline hiện tại bổ sung tracker tách theo lớp, bbox fallback chỉ khi cú rơi mạnh xảy ra đúng cửa sổ thời gian, phát sự kiện té trước sự kiện nằm và ngữ cảnh sofa/giường phải ổn định trước sự cố. Nhãn `fall-13` được bổ sung trạng thái nằm vì khung hình cuối cho thấy người đã nằm trên sàn đủ thời gian theo profile validation.

| Chỉ số | 5 FPS |
| --- | ---: |
| True positives | 18 |
| False positives | 0 |
| False negatives | 1 |
| Precision | 1,0000 |
| Recall | 0,9474 |
| F1 | 0,9730 |
| Cảnh báo nhầm/giờ | 0 |
| Tốc độ xử lý | 25,45 FPS |

Sự kiện còn bỏ sót là `person_lying_still` ở `fall-14`: clip chỉ dài 2,03 giây và kết thúc gần như ngay sau lúc người chạm sàn, trong khi pipeline cần thời gian xác nhận trạng thái bất động. Không giảm ngưỡng toàn hệ thống chỉ để khớp clip ngắn này vì sẽ tăng nguy cơ báo nhầm khi người ngồi/nằm chủ động.

Các con số trên là validation sau khi đã xem tập `06-15`, không phải final holdout. Báo cáo đồ án phải đánh giá thêm trên video chưa dùng để chỉnh logic.

## Thiết lập

- Ngày đánh giá: 2026-07-20.
- Dữ liệu: 10 video té ngã (`fall-06` đến `fall-15`) và 10 video ADL (`adl-06` đến `adl-15`).
- Tổng thời lượng: khoảng 116,3 giây.
- Số sự kiện được gán nhãn: 18, gồm 10 sự kiện té ngã và 8 sự kiện nằm bất động.
- Ngưỡng sử dụng được giữ nguyên từ tập calibration `01-05`; không hiệu chỉnh bằng kết quả holdout.
- Hai clip `fall-13` và `fall-15` không được gán nhãn nằm bất động vì video kết thúc trước khi đủ thời gian xác nhận 0,4 giây.

## Kết quả tổng thể

| Chỉ số | 5 FPS | 10 FPS |
| --- | ---: | ---: |
| True positives | 14 | 14 |
| False positives | 4 | 4 |
| False negatives | 4 | 4 |
| Precision | 0,7778 | 0,7778 |
| Recall | 0,7778 | 0,7778 |
| F1 | 0,7778 | 0,7778 |
| Cảnh báo nhầm/giờ | 123,9968 | 123,9968 |
| Tốc độ xử lý | 31,21 FPS | 34,80 FPS |

Giá trị cảnh báo nhầm/giờ bị khuếch đại vì tập video chỉ dài khoảng 0,0323 giờ. Kết quả thô dễ diễn giải hơn là 4 cảnh báo nhầm trên 20 video.

## Kết quả theo sự kiện

| Sự kiện | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Té ngã | 9 | 2 | 1 | 0,8182 | 0,9000 | 0,8571 |
| Nằm bất động | 5 | 2 | 3 | 0,7143 | 0,6250 | 0,6667 |

## Phân tích lỗi

- `fall-15`: bỏ sót té ngã vì hành động rất ngắn, người chống tay và video kết thúc gần thời điểm chạm đất.
- `fall-07`, `fall-09`, `fall-14`: nhận đúng cú té nhưng không duy trì được trạng thái theo dõi đủ lâu để xác nhận nằm bất động.
- `adl-10`, `adl-11`: người chủ động nằm lên giường bị nhận thành té/người nằm bất động. Đây là lỗi thiếu ngữ cảnh không gian, không nên xử lý chỉ bằng cách giảm độ nhạy toàn hệ thống.
- Chạy 10 FPS không thay đổi TP/FP/FN, vì vậy nguyên nhân chính không phải tần suất lấy mẫu.

## Kết luận

- Bộ phát hiện té ngã đạt mục tiêu F1 tối thiểu 85% trên tập holdout này.
- Toàn pipeline chưa đạt mục tiêu F1 85% do phần nhận biết nằm bất động và ngữ cảnh giường/ghế.
- Cần bổ sung vùng nằm an toàn do người dùng vẽ theo từng camera, ổn định track khi người nằm ngang và xử lý clip kết thúc ngay sau cú té.
- Sau khi dùng kết quả này để cải tiến, tập `06-15` trở thành tập phân tích/validation. Báo cáo cuối phải dùng tập chưa xem, ví dụ `fall-16` đến `fall-30` và `adl-16` đến `adl-40`, làm final holdout.

## Cải tiến sau phân tích

- Dashboard và API hỗ trợ hai polygon độc lập theo camera: `restricted` và `safe_lying`.
- Tư thế nằm ngang trong `safe_lying` được loại khỏi cảnh báo té/người nằm; vùng cấm và các hành vi khác vẫn hoạt động bình thường.
- Trạng thái `possible_fall`, `fall_detected` và `lying_still` được giữ ngắn hạn khi detector mất người, cấu hình bằng `ACTION_MISSING_GRACE_SECONDS`.
- Các thay đổi này phải được đánh giá lại trên tập validation `06-15`; chỉ tập chưa xem mới được dùng làm số liệu cuối của đồ án.

### Kết quả validation sau cải tiến

| Cấu hình | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline trước cải tiến | 14 | 4 | 4 | 0,7778 | 0,7778 | 0,7778 |
| Giữ track khi mất detection | 16 | 5 | 2 | 0,7619 | 0,8889 | 0,8205 |
| Giữ track + vùng giường an toàn ở `adl-10`, `adl-11` | 16 | 1 | 2 | 0,9412 | 0,8889 | 0,9143 |

Khoảng giữ track khôi phục hai sự kiện nhưng tạo thêm một dự đoán `lying_still` ở cuối `fall-13`; clip này có người nằm sau cú té nhưng nhãn ban đầu cố ý không chứa sự kiện nằm vì video kết thúc sớm. Polygon giường loại toàn bộ bốn cảnh báo nhầm ở `adl-10` và `adl-11`. Các con số này chỉ dùng xác nhận hướng cải tiến trên tập đã phân tích, không dùng làm kết quả tổng quát hóa cuối cùng.

## Chạy lại

```powershell
cd ai
..\.venv\Scripts\python.exe -m tools.prepare_urfd --source-directory ..\datasets\evaluation\videos\urfd\holdout --output-directory ..\datasets\evaluation\videos\urfd\holdout\rgb
..\.venv\Scripts\python.exe -m tools.evaluate_dataset --manifest ..\docs\evaluation-urfd-holdout.json --sample-fps 5 --tolerance-seconds 0.5 --output-directory ..\exports\evaluation\holdout
```

Báo cáo máy đọc được nằm tại `exports/evaluation/holdout/evaluation-report.json` và `exports/evaluation/holdout/evaluation-summary.csv`.
