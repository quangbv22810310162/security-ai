class VisionAgent:

    def analyze(self, context):
        return {
            "objects_count": len(context.behavior_states),
            "events_count": len(context.events),
            "risks_count": len(context.risk_states),
            "alerts_count": len(context.alerts),
        }