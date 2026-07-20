import json


class DailyReportService:

    def build_prompt(self, reports):
        data = [
            {
                "id": row[0],
                "created_at": row[1],
                "overall_risk": row[2],
                "summary": row[3],
                "recommendation": row[4]
            }
            for row in reports
        ]

        return f"""
/no_think

Bạn là AI giám sát an ninh.

Luôn trả lời hoàn toàn bằng tiếng Việt.
Tạo báo cáo an ninh hằng ngày từ danh sách sự cố bên dưới.
Chỉ sử dụng dữ liệu được cung cấp và không tự tạo thông tin.

Dữ liệu sự cố:
{json.dumps(data, ensure_ascii=False, indent=2)}

Định dạng đầu ra:
1. Tổng quan trong ngày
2. Tổng số sự cố
3. Sự cố rủi ro cao
4. Mẫu hành vi thường gặp
5. Đề xuất cải tiến

Giới hạn dưới 180 từ.
"""
