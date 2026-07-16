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

You are an AI Security Timeline Analyst.

Convert the security timeline into a clear chronological explanation.
Use only the data below.

Data:
{json.dumps(data, ensure_ascii=False, indent=2)}

Output format:
- What happened first
- How the risk changed
- What action was recommended
- Final situation

Keep it under 150 words.
"""