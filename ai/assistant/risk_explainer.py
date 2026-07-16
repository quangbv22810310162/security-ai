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

You are an AI Security Risk Explainer.

Explain why the current scene is classified as risky.
Use only the data below.

Data:
{json.dumps(data, ensure_ascii=False, indent=2)}

Output format:
1. Risk level
2. Main reason
3. Evidence
4. Recommended action

Keep it under 120 words.
"""