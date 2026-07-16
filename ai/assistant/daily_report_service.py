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

You are an AI Security Supervisor.

Create a daily security report from the incident list below.

Incident Data:
{json.dumps(data, ensure_ascii=False, indent=2)}

Output format:
1. Daily Overview
2. Total Incidents
3. High Risk Incidents
4. Common Patterns
5. Recommended Improvements

Keep it under 180 words.
"""