import json


class SessionSummaryService:

    def build_summary(self, state, memory):
        if state is None:
            return {
                "error": "No security state available."
            }

        stats = state.stats
        officer = state.officer
        risks = state.risks
        alerts = state.alerts
        timeline = state.timeline

        highest_risk = officer.get("risk_level", "LOW")

        return {
            "session_status": "active",
            "highest_risk": highest_risk,
            "active_objects": stats.get("active_objects", 0),
            "persons": stats.get("persons", 0),
            "animals": stats.get("animals", 0),
            "high_risk_count": stats.get("high_risk", 0),
            "medium_risk_count": stats.get("medium_risk", 0),
            "current_summary": officer.get("summary"),
            "current_recommendation": officer.get("recommendation"),
            "risk_items": risks[-10:],
            "alert_items": alerts[-10:],
            "timeline_items": timeline[:10],
            "conversation_count": len(memory),
            "recent_questions": [
                item["question"]
                for item in memory[-5:]
            ]
        }

    def build_prompt(self, summary_data):
        return f"""
/no_think

You are an AI Security Supervisor.

Write a concise security session summary based only on this data.

Data:
{json.dumps(summary_data, ensure_ascii=False, indent=2)}

Output format:
- Overall situation
- Key risks
- Recommended next action

Keep it under 120 words.
"""