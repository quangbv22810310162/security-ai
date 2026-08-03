import supervision as sv
import numpy as np

from settings.app_settings import AppSettings


class Inference:

    def __init__(
        self,
        detector,
        confidence=None,
        iou=None,
        support_surface_confidence=None
    ):
        self.detector = detector
        self.confidence = (
            AppSettings.CONFIDENCE
            if confidence is None
            else confidence
        )
        self.iou = AppSettings.IOU if iou is None else iou
        self.support_surface_confidence = (
            AppSettings.SUPPORT_SURFACE_CONFIDENCE
            if support_surface_confidence is None
            else float(support_surface_confidence)
        )

    def run(self, frame):
        results = self.detector.detect(
            frame,
            confidence=min(
                self.confidence,
                self.support_surface_confidence
            )
        )

        detections = sv.Detections.from_ultralytics(results[0])

        if len(detections) > 0:
            support_mask = np.isin(
                detections.class_id,
                AppSettings.SUPPORT_SURFACE_CLASS_IDS
            )
            confidence_mask = (
                detections.confidence >= self.confidence
            )
            support_confidence_mask = (
                support_mask
                & (
                    detections.confidence
                    >= self.support_surface_confidence
                )
            )
            detections = detections[
                confidence_mask | support_confidence_mask
            ]

        detections = detections.with_nms(
            threshold=self.iou,
            class_agnostic=False
        )

        return detections
