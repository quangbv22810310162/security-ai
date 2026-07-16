import supervision as sv


class Inference:

    def __init__(self, detector):
        self.detector = detector

    def run(self, frame):
        results = self.detector.detect(frame)

        detections = sv.Detections.from_ultralytics(results[0])

        detections = detections.with_nms(
            threshold=0.5,
            class_agnostic=True
        )

        return detections