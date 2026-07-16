import cv2
import supervision as sv
import time

from settings.app_settings import AppSettings


class Visualizer:

    def __init__(self):
        self.box_annotator = sv.BoxAnnotator()
        self.label_annotator = sv.LabelAnnotator()
        self.prev_time = time.time()

        self.restricted_zone = AppSettings.RESTRICTED_ZONE

    def draw(
        self,
        frame,
        detections,
        behavior_states=None,
        risk_states=None
    ):
        labels = []

        state_by_id = {}
        risk_by_id = {}

        if behavior_states is not None:
            for state in behavior_states:
                state_by_id[state.tracker_id] = state

        if risk_states is not None:
            for risk in risk_states:
                risk_by_id[risk.tracker_id] = risk

        if detections.tracker_id is not None:
            for tracker_id in detections.tracker_id:
                tracker_id = int(tracker_id)

                if tracker_id in state_by_id:
                    state = state_by_id[tracker_id]

                    risk_text = "none"
                    if tracker_id in risk_by_id:
                        risk_text = risk_by_id[tracker_id].risk_level.value

                    label = (
                        f"ID {tracker_id} | "
                        f"{state.object_type.value} | "
                        f"{state.status} | "
                        f"risk: {risk_text}"
                    )
                else:
                    label = f"ID {tracker_id}"

                labels.append(label)

        frame = self.box_annotator.annotate(
            scene=frame,
            detections=detections
        )

        frame = self.label_annotator.annotate(
            scene=frame,
            detections=detections,
            labels=labels
        )

        x1, y1, x2, y2 = self.restricted_zone

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            (0, 0, 255),
            2
        )

        cv2.putText(
            frame,
            "Restricted Zone",
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 255),
            2
        )

        current = time.time()
        fps = 1 / (current - self.prev_time)
        self.prev_time = current

        cv2.putText(
            frame,
            f"FPS: {fps:.1f}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2
        )

        return frame