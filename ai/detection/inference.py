import supervision as sv

from settings.app_settings import AppSettings


class Inference:

    def __init__(self, detector, confidence=None, iou=None):
        self.detector = detector
        self.confidence = (
            AppSettings.CONFIDENCE
            if confidence is None
            else confidence
        )
        self.iou = AppSettings.IOU if iou is None else iou

    def run(self, frame):
        results = self.detector.detect(
            frame,
            confidence=self.confidence
        )

        detections = sv.Detections.from_ultralytics(results[0])

        detections = detections.with_nms(
            threshold=self.iou,
            class_agnostic=True
        )

        return detections
