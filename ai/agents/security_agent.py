class SecurityAgent:

    def analyze(self, context):
        findings = []

        for event in context.events:
            findings.append({
                "tracker_id": event.tracker_id,
                "event_type": event.event_type.value,
                "object_type": event.object_type.value,
                "message": event.message,
                "duration": event.duration,
            })

        return findings