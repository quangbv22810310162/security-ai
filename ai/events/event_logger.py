class EventLogger:

    def __init__(self):
        self.last_events = {}
        self.pending_events = {}
        self.pending_counts = {}

        self.confirm_frames = 5

    def log(self, events, risk_states):
        risk_by_id = {
            risk.tracker_id: risk
            for risk in risk_states
        }

        for event in events:
            tracker_id = event.tracker_id
            current_event = event.event_type
            last_event = self.last_events.get(tracker_id)

            if last_event == current_event:
                self.pending_events.pop(tracker_id, None)
                self.pending_counts.pop(tracker_id, None)
                continue

            pending_event = self.pending_events.get(tracker_id)

            if pending_event == current_event:
                self.pending_counts[tracker_id] += 1
            else:
                self.pending_events[tracker_id] = current_event
                self.pending_counts[tracker_id] = 1

            if self.pending_counts[tracker_id] < self.confirm_frames:
                continue

            self.last_events[tracker_id] = current_event
            self.pending_events.pop(tracker_id, None)
            self.pending_counts.pop(tracker_id, None)

            risk = risk_by_id.get(tracker_id)

            risk_text = "none"
            reason = "No reason"

            if risk is not None:
                risk_text = risk.risk_level.value
                reason = risk.reason

            print(
                f"[EVENT CHANGE] "
                f"ID:{tracker_id} | "
                f"{event.object_type.value} | "
                f"{event.event_type.value} | "
                f"risk:{risk_text} | "
                f"{reason}"
            )