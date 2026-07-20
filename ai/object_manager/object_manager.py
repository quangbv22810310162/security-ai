import time

from object_manager.tracked_object import TrackedObject
from object_manager.state_updater import StateUpdater
from objects.object_mapper import ObjectMapper


class ObjectManager:

    def __init__(self):
        self.objects = {}
        self.state_updater = StateUpdater()

    def update(self, detections, current_time=None):
        current_time = (
            time.time()
            if current_time is None
            else float(current_time)
        )
        tracked_objects = []

        if detections.tracker_id is None:
            return tracked_objects

        for xyxy, tracker_id, class_id, confidence in zip(
            detections.xyxy,
            detections.tracker_id,
            detections.class_id,
            detections.confidence
        ):
            x1, y1, x2, y2 = xyxy

            center_x = int((x1 + x2) / 2)
            center_y = int((y1 + y2) / 2)

            tracker_id = int(tracker_id)
            class_id = int(class_id)
            confidence = float(confidence)

            if tracker_id < 0:
                continue

            object_type = ObjectMapper.map_coco(class_id)

            object_key = f"{object_type.value}_{tracker_id}"

            if object_key not in self.objects:
                self.objects[object_key] = TrackedObject(
                    tracker_id=tracker_id,
                    class_id=class_id,
                    object_type=object_type,
                    confidence=confidence,
                    first_seen=current_time,
                    last_seen=current_time,
                    center=(center_x, center_y),
                    history=[(center_x, center_y)],
                    bbox=tuple(float(value) for value in xyxy)
                )

            tracked_object = self.objects[object_key]

            tracked_object.confidence = confidence
            tracked_object.bbox = tuple(
                float(value)
                for value in xyxy
            )

            previous_last_seen = tracked_object.last_seen

            self.state_updater.update_position(
                tracked_object,
                (center_x, center_y),
                current_time
            )

            # restore previous last_seen for correct speed delta
            tracked_object.last_seen = previous_last_seen

            self.state_updater.update_motion(
                tracked_object,
                current_time
            )

            tracked_object.last_seen = current_time

            tracked_objects.append(tracked_object)

        return tracked_objects
