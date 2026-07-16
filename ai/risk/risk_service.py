from risk.object_risk_analyzer import ObjectRiskAnalyzer


class RiskService:

    def __init__(self):
        self.object_risk_analyzer = ObjectRiskAnalyzer()

    def process(self, behavior_states):

        risk_states = []

        for state in behavior_states:
            risk_state = self.object_risk_analyzer.analyze(state)
            risk_states.append(risk_state)

        return risk_states