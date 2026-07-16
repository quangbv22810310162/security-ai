from ultralytics import YOLO

from settings.app_settings import AppSettings


class Detector:

    def __init__(self):
        self.model = YOLO(AppSettings.MODEL_PATH)

    def detect(self, frame):
        return self.model(
            frame,
            imgsz=AppSettings.IMAGE_SIZE,
            conf=AppSettings.CONFIDENCE,
            iou=AppSettings.IOU,
            classes=AppSettings.DETECT_CLASSES,
            verbose=False
        )