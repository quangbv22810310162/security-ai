import json


class TimelineNarrator:

    def build_prompt(self, state):
        if state is None:
            return None

        data = {
            "timeline": state.timeline[:15],
            "events": state.events[:10],
            "risks": state.risks[:10],
            "decisions": state.decisions[:10],
            "officer": state.officer
        }

        return f"""
/no_think

Bạn là AI phân tích dòng thời gian an ninh.

Luôn trả lời hoàn toàn bằng tiếng Việt.
Chuyển dòng thời gian an ninh thành phần giải thích rõ ràng theo thứ tự.
Chỉ sử dụng dữ liệu bên dưới và không tự tạo thông tin.

Dữ liệu:
{json.dumps(data, ensure_ascii=False, indent=2)}

Định dạng đầu ra:
- Sự việc xảy ra đầu tiên
- Diễn biến thay đổi mức rủi ro
- Hành động đã được khuyến nghị
- Tình hình cuối cùng

Giới hạn dưới 150 từ.
"""
