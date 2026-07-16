import json


class IncidentInvestigator:

    def build_prompt(self, report):
        return f"""
/no_think

You are an AI Security Incident Investigator.

Investigate the incident using only the data below.
Do not invent information.

Incident Data:
{json.dumps(report, ensure_ascii=False, indent=2)}

Write the investigation report with this format:

1. Incident Overview
2. Evidence
3. Risk Explanation
4. Recommended Actions
5. Final Assessment

Keep it concise and practical.
"""

    def build_basic_investigation(self, report):
        return {
            "incident_id": report.get("id"),
            "overall_risk": report.get("overall_risk"),
            "summary": report.get("summary"),
            "recommendation": report.get("recommendation")
        }