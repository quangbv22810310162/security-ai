import cv2
import numpy as np
import supervision as sv
import time

from settings.app_settings import AppSettings


class Visualizer:

    pose_connections = (
        ("left_shoulder", "right_shoulder"),
        ("left_shoulder", "left_elbow"),
        ("left_elbow", "left_wrist"),
        ("right_shoulder", "right_elbow"),
        ("right_elbow", "right_wrist"),
        ("left_shoulder", "left_hip"),
        ("right_shoulder", "right_hip"),
        ("left_hip", "right_hip"),
        ("left_hip", "left_knee"),
        ("left_knee", "left_ankle"),
        ("right_hip", "right_knee"),
        ("right_knee", "right_ankle")
    )

    def __init__(self, camera_id=None, zone_provider=None):
        self.box_annotator = sv.BoxAnnotator()
        self.label_annotator = sv.LabelAnnotator()
        self.prev_time = time.time()

        self.camera_id = camera_id
        self.zone_provider = zone_provider
        self.restricted_zone = AppSettings.RESTRICTED_ZONE

    def draw(
        self,
        frame,
        detections,
        behavior_states=None,
        risk_states=None,
        pose_observations=None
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

        self._draw_poses(frame, pose_observations or [])

        self._draw_zones(frame)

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

    def _draw_poses(self, frame, pose_observations):
        for observation in pose_observations:
            for first_name, second_name in self.pose_connections:
                first = observation.keypoints.get(first_name)
                second = observation.keypoints.get(second_name)

                if first is None or second is None:
                    continue

                cv2.line(
                    frame,
                    (round(first.x), round(first.y)),
                    (round(second.x), round(second.y)),
                    (56, 189, 248),
                    2,
                    cv2.LINE_AA
                )

            for point in observation.keypoints.values():
                cv2.circle(
                    frame,
                    (round(point.x), round(point.y)),
                    3,
                    (34, 197, 94),
                    -1,
                    cv2.LINE_AA
                )

    def _draw_zones(self, frame):
        if self.zone_provider is None:
            self._draw_legacy_zone(frame)
            return

        height, width = frame.shape[:2]
        zones = self.zone_provider.get(self.camera_id)

        if not zones:
            return

        overlay = frame.copy()

        for zone in zones:
            zone_type = zone.get("type", "restricted")
            color = {
                "safe_lying": (255, 160, 0),
                "climb": (0, 165, 255)
            }.get(zone_type, (0, 0, 255))
            points = np.array(
                [
                    [
                        round(float(point["x"]) * width),
                        round(float(point["y"]) * height)
                    ]
                    for point in zone["points"]
                ],
                dtype=np.int32
            )
            cv2.fillPoly(overlay, [points], color)
            cv2.polylines(
                frame,
                [points],
                True,
                color,
                2,
                cv2.LINE_AA
            )
            label_x, label_y = points[0]
            cv2.putText(
                frame,
                zone["name"],
                (int(label_x), max(24, int(label_y) - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                color,
                2
            )

        cv2.addWeighted(overlay, 0.14, frame, 0.86, 0, frame)

    def _draw_legacy_zone(self, frame):
        x1, y1, x2, y2 = self.restricted_zone
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
        cv2.putText(
            frame,
            "Restricted Zone",
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 255),
            2
        )
