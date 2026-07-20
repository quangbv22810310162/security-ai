class AssistantContext:

    def build(self, state, memory=None):
        if state is None:
            return {
                "available": False,
                "message": "Chưa có dữ liệu giám sát an ninh.",
                "memory": memory or []
            }

        return {
            "available": True,
            "stats": state.stats,
            "objects": state.objects,
            "events": state.events,
            "risks": state.risks,
            "decisions": state.decisions,
            "officer": state.officer,
            "timeline": state.timeline,
            "memory": memory or []
        }
