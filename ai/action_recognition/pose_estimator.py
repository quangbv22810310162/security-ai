import logging
import threading

import numpy as np

from action_recognition.models import PoseKeypoint, PoseObservation
from objects.object_type import ObjectType
from settings.app_settings import AppSettings


LOGGER = logging.getLogger(__name__)

COCO_KEYPOINT_NAMES = (
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle"
)


class PoseEstimator:

    shared_models = {}
    load_lock = threading.Lock()
    inference_lock = threading.Lock()

    def __init__(
        self,
        settings=AppSettings,
        model=None,
        enabled=None
    ):
        self.enabled = (
            settings.POSE_ENABLED
            if enabled is None
            else bool(enabled)
        )
        self.model_path = settings.POSE_MODEL_PATH
        self.image_size = settings.POSE_IMAGE_SIZE
        self.confidence = settings.POSE_CONFIDENCE
        self.keypoint_confidence = settings.POSE_KEYPOINT_CONFIDENCE
        self.match_iou = settings.POSE_MATCH_IOU
        self.interval_frames = max(1, settings.POSE_INTERVAL_FRAMES)
        self.device = settings.POSE_DEVICE
        self.frame_index = 0
        self.cache = {}
        self.model = model

        if self.enabled and self.model is None:
            self.model = self._shared_model(self.model_path)

    def estimate(self, frame, tracked_objects):
        people = [
            item
            for item in tracked_objects
            if item.object_type == ObjectType.PERSON
        ]
        active_ids = {item.tracker_id for item in people}
        self.cache = {
            tracker_id: observation
            for tracker_id, observation in self.cache.items()
            if tracker_id in active_ids
        }

        if not self.enabled or self.model is None or not people:
            return []

        should_infer = self.frame_index % self.interval_frames == 0
        self.frame_index += 1

        if not should_infer:
            return list(self.cache.values())

        try:
            kwargs = {
                "imgsz": self.image_size,
                "conf": self.confidence,
                "verbose": False
            }

            if self.device:
                kwargs["device"] = self.device

            with self.inference_lock:
                results = self.model(frame, **kwargs)

            observations = self._match_results(results, people)
            self.cache = {
                item.tracker_id: item
                for item in observations
            }
            return observations
        except Exception:
            LOGGER.exception("Pose inference failed; bbox fallback remains active.")
            return list(self.cache.values())

    def _match_results(self, results, tracked_objects):
        if not results:
            return []

        result = results[0]
        boxes = getattr(result, "boxes", None)
        keypoints = getattr(result, "keypoints", None)

        if boxes is None or keypoints is None:
            return []

        boxes_xyxy = self._numpy(boxes.xyxy)
        boxes_confidence = self._numpy(boxes.conf)
        keypoint_data = self._numpy(keypoints.data)

        if boxes_xyxy.size == 0 or keypoint_data.size == 0:
            return []

        candidates = [
            self._candidate(
                boxes_xyxy[index],
                boxes_confidence[index],
                keypoint_data[index]
            )
            for index in range(min(len(boxes_xyxy), len(keypoint_data)))
        ]
        observations = []
        used_candidates = set()

        for tracked_object in tracked_objects:
            best_index = None
            best_iou = 0.0

            for index, candidate in enumerate(candidates):
                if index in used_candidates:
                    continue

                iou = self._iou(tracked_object.bbox, candidate["bbox"])

                if iou > best_iou:
                    best_iou = iou
                    best_index = index

            if best_index is None or best_iou < self.match_iou:
                continue

            used_candidates.add(best_index)
            candidate = candidates[best_index]
            observations.append(
                PoseObservation(
                    tracker_id=tracked_object.tracker_id,
                    bbox=candidate["bbox"],
                    confidence=candidate["confidence"],
                    keypoints=candidate["keypoints"]
                )
            )

        return observations

    def _candidate(self, bbox, confidence, keypoint_data):
        points = {}

        for index, values in enumerate(keypoint_data):
            if index >= len(COCO_KEYPOINT_NAMES) or len(values) < 2:
                continue

            point_confidence = float(values[2]) if len(values) >= 3 else 1.0

            if point_confidence < self.keypoint_confidence:
                continue

            points[COCO_KEYPOINT_NAMES[index]] = PoseKeypoint(
                x=float(values[0]),
                y=float(values[1]),
                confidence=point_confidence
            )

        return {
            "bbox": tuple(float(value) for value in bbox),
            "confidence": float(confidence),
            "keypoints": points
        }

    @classmethod
    def _shared_model(cls, model_path):
        try:
            from ultralytics import YOLO
        except ImportError as error:
            raise RuntimeError(
                "POSE_ENABLED requires the ultralytics package."
            ) from error

        with cls.load_lock:
            if model_path not in cls.shared_models:
                cls.shared_models[model_path] = YOLO(model_path)

        return cls.shared_models[model_path]

    @staticmethod
    def _numpy(value):
        if hasattr(value, "detach"):
            value = value.detach()

        if hasattr(value, "cpu"):
            value = value.cpu()

        if hasattr(value, "numpy"):
            value = value.numpy()

        return np.asarray(value)

    @staticmethod
    def _iou(first, second):
        first_x1, first_y1, first_x2, first_y2 = first
        second_x1, second_y1, second_x2, second_y2 = second
        intersection_x1 = max(first_x1, second_x1)
        intersection_y1 = max(first_y1, second_y1)
        intersection_x2 = min(first_x2, second_x2)
        intersection_y2 = min(first_y2, second_y2)
        intersection_width = max(0.0, intersection_x2 - intersection_x1)
        intersection_height = max(0.0, intersection_y2 - intersection_y1)
        intersection = intersection_width * intersection_height
        first_area = max(0.0, first_x2 - first_x1) * max(
            0.0,
            first_y2 - first_y1
        )
        second_area = max(0.0, second_x2 - second_x1) * max(
            0.0,
            second_y2 - second_y1
        )
        union = first_area + second_area - intersection

        return intersection / union if union > 0 else 0.0
