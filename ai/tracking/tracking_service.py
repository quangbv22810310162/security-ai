from .tracker import Tracker


class TrackingService:

    def __init__(self):
        self.tracker = Tracker()

    def process(self, detections):
        """
        Nhận detections từ Detection module
        Trả về detections đã được gán tracker_id
        """
        tracked_detections = self.tracker.update(detections)
        return tracked_detections