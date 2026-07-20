import json


class RiskExplainer:

    def build_prompt(self, state):
        if state is None:
            return None

        data = {
            "objects": state.objects[:5],
            "events": state.events[:5],
            "risks": state.risks[:5],
            "decisions": state.decisions[:5],
            "officer": state.officer
        }

        return f"""
/no_think

Bạn là AI chuyên giải thích rủi ro an ninh.

Luôn trả lời hoàn toàn bằng tiếng Việt.
Giải thích vì sao hiện trường hiện tại được phân loại là có rủi ro.
Chỉ sử dụng dữ liệu bên dưới và không tự tạo thông tin.

Dữ liệu:
{json.dumps(data, ensure_ascii=False, indent=2)}

Định dạng đầu ra:
1. Mức rủi ro
2. Lý do chính
3. Bằng chứng
4. Hành động được khuyến nghị

Giới hạn dưới 120 từ.
"""
