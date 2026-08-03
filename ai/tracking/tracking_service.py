import numpy as np
import supervision as sv

from .tracker import Tracker


class TrackingService:

    tracker_id_stride = 1_000_000

    def __init__(self, tracker_factory=None):
        self.tracker_factory = tracker_factory or Tracker
        self.trackers = {}

    def process(self, detections):
        """
        Nhận detections từ Detection module
        Trả về detections đã được gán tracker_id
        """
        class_ids = set(
            int(class_id)
            for class_id in (
                detections.class_id
                if detections.class_id is not None
                else []
            )
        )
        active_class_ids = class_ids | set(self.trackers)
        tracked_groups = []

        for class_id in sorted(active_class_ids):
            tracker = self.trackers.setdefault(
                class_id,
                self.tracker_factory()
            )
            class_detections = (
                detections[detections.class_id == class_id]
                if class_id in class_ids
                else sv.Detections.empty()
            )
            tracked = tracker.update(class_detections)

            if tracked.tracker_id is not None:
                tracked.tracker_id = (
                    tracked.tracker_id.astype(np.int64)
                    + class_id * self.tracker_id_stride
                )

            if len(tracked) > 0:
                tracked_groups.append(tracked)

        if not tracked_groups:
            return sv.Detections.empty()

        return sv.Detections.merge(tracked_groups)
