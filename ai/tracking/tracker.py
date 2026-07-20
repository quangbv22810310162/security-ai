class Tracker:

    def __init__(self, tracker=None):
        self.tracker = (
            tracker
            if tracker is not None
            else self._create_tracker()
        )

    def update(self, detections):
        if hasattr(self.tracker, "update"):
            return self.tracker.update(detections)

        return self.tracker.update_with_detections(detections)

    @staticmethod
    def _create_tracker():
        try:
            from trackers import ByteTrackTracker

            return ByteTrackTracker()
        except ImportError:
            import supervision as sv

            return sv.ByteTrack()
