import time


class IncidentReportService:

    def build_from_state(self, state):
        if state is None:
            return {
                "error": "No security state available"
            }

        return {
            "generated_at": time.time(),
            "camera_id": state.camera_id,
            "camera_name": state.camera_name,
            "overall_risk": state.officer.get("risk_level"),
            "summary": state.officer.get("summary"),
            "recommendation": state.officer.get("recommendation"),
            "snapshot_path": state.snapshot_path,
            "stats": state.stats,
            "objects": state.objects,
            "events": state.events,
            "risks": state.risks,
            "alerts": state.alerts,
            "decisions": state.decisions,
            "timeline": state.timeline
        }
