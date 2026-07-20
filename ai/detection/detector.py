import threading

from ultralytics import YOLO

from settings.app_settings import AppSettings


class Detector:

    shared_model = None
    load_lock = threading.Lock()
    inference_lock = threading.Lock()

    def __init__(self):
        with self.load_lock:
            if self.__class__.shared_model is None:
                self.__class__.shared_model = YOLO(
                    AppSettings.MODEL_PATH
                )

        self.model = self.__class__.shared_model

    def detect(self, frame, confidence=None):
        with self.inference_lock:
            return self.model(
                frame,
                imgsz=AppSettings.IMAGE_SIZE,
                conf=(
                    AppSettings.CONFIDENCE
                    if confidence is None
                    else confidence
                ),
                iou=AppSettings.IOU,
                classes=AppSettings.DETECT_CLASSES,
                verbose=False
            )
