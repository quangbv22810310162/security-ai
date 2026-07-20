import json


class IncidentInvestigator:

    def build_prompt(self, report):
        return f"""
/no_think

Bạn là AI điều tra sự cố an ninh.

Luôn trả lời hoàn toàn bằng tiếng Việt.
Điều tra sự cố chỉ bằng dữ liệu bên dưới và không tự tạo thông tin.

Dữ liệu sự cố:
{json.dumps(report, ensure_ascii=False, indent=2)}

Viết báo cáo điều tra theo định dạng:

1. Tổng quan sự cố
2. Bằng chứng
3. Giải thích rủi ro
4. Hành động được khuyến nghị
5. Đánh giá cuối cùng

Trình bày ngắn gọn và thực tế.
"""

    def build_basic_investigation(self, report):
        return {
            "incident_id": report.get("id"),
            "overall_risk": report.get("overall_risk"),
            "summary": report.get("summary"),
            "recommendation": report.get("recommendation")
        }
