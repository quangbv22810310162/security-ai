import json


class PromptBuilder:

    def build(self, question, context):
        if not context.get("available"):
            return "Chưa có dữ liệu giám sát an ninh."

        q = question.lower()

        stats = context.get("stats", {})
        objects = context.get("objects", [])
        events = context.get("events", [])
        risks = context.get("risks", [])
        decisions = context.get("decisions", [])
        officer = context.get("officer", {})
        timeline = context.get("timeline", [])
        memory = context.get("memory", [])

        relevant_context = {
            "stats": stats,
            "officer_assessment": officer
        }

        if self._asks_about_count(q):
            relevant_context["objects_count"] = {
                "active_objects": stats.get("active_objects", 0),
                "persons": stats.get("persons", 0),
                "animals": stats.get("animals", 0),
                "high_risk": stats.get("high_risk", 0),
                "medium_risk": stats.get("medium_risk", 0)
            }

        elif self._asks_about_risk(q):
            relevant_context["risks"] = risks[:5]
            relevant_context["high_risk_objects"] = [
                obj for obj in objects
                if obj.get("risk_level") == "high"
            ][:5]

        elif self._asks_about_action(q):
            relevant_context["decisions"] = decisions[:5]
            relevant_context["risks"] = risks[:5]

        elif self._asks_about_zone(q):
            relevant_context["restricted_zone_objects"] = [
                obj for obj in objects
                if obj.get("in_restricted_zone")
            ][:5]
            relevant_context["events"] = events[:5]

        elif self._asks_about_timeline(q):
            relevant_context["timeline"] = timeline[:10]
            relevant_context["events"] = events[:5]

        else:
            relevant_context["objects"] = objects[:5]
            relevant_context["events"] = events[:5]
            relevant_context["risks"] = risks[:5]
            relevant_context["decisions"] = decisions[:5]

        compact_context = json.dumps(
            relevant_context,
            ensure_ascii=False,
            indent=2
        )

        recent_memory = json.dumps(
            memory[-5:],
            ensure_ascii=False,
            indent=2
        )

        return f"""
/no_think

Bạn là Trợ lý AI điều tra an ninh.

Luôn trả lời hoàn toàn bằng tiếng Việt.
Chỉ trả lời từ dữ liệu giám sát và hội thoại gần đây được cung cấp.
Trình bày ngắn gọn, thực tế, rõ ràng và không tự tạo thông tin.
Độ dài tối đa: 80 từ.

Dữ liệu giám sát:
{compact_context}

Hội thoại gần đây:
{recent_memory}

Câu hỏi của người dùng:
{question}

Trả lời:
"""

    def _asks_about_count(self, q):
        return (
            "how many" in q
            or "count" in q
            or "bao nhiêu" in q
            or "mấy người" in q
            or "có bao nhiêu" in q
        )

    def _asks_about_risk(self, q):
        return (
            "risk" in q
            or "danger" in q
            or "dangerous" in q
            or "high risk" in q
            or "nguy hiểm" in q
            or "rủi ro" in q
        )

    def _asks_about_action(self, q):
        return (
            "action" in q
            or "recommend" in q
            or "what should" in q
            or "do gì" in q
            or "nên làm gì" in q
            or "khuyến nghị" in q
        )

    def _asks_about_zone(self, q):
        return (
            "zone" in q
            or "restricted" in q
            or "vùng cấm" in q
            or "khu vực cấm" in q
        )

    def _asks_about_timeline(self, q):
        return (
            "timeline" in q
            or "what happened" in q
            or "history" in q
            or "diễn biến" in q
            or "đã xảy ra" in q
        )
