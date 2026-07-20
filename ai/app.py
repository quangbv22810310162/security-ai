import time

import cv2

from detection.camera import Camera
from detection.detector import Detector
from detection.inference import Inference
from detection.visualizer import Visualizer
from detection.config import WINDOW_NAME

from tracking.tracking_service import TrackingService
from object_manager.object_manager import ObjectManager

from behavior.behavior_service import BehaviorService
from action_recognition.action_recognition_service import (
    ActionRecognitionService
)
from action_recognition.pose_estimator import PoseEstimator

from events.event_service import EventService
from events.event_logger import EventLogger

from risk.risk_service import RiskService

from alerts.alert_service import AlertService
from storage.alert_repository import AlertRepository
from storage.snapshot_service import SnapshotService

from agent.context_builder import ContextBuilder

from agents.vision_agent import VisionAgent
from agents.security_agent import SecurityAgent
from agents.notification_agent import NotificationAgent

from decision.decision_engine import DecisionEngine
from llm.security_officer import SecurityOfficer
from timeline.timeline_engine import TimelineEngine


class SecurityAIApp:

    def __init__(
        self,
        camera=None,
        camera_id=None,
        zone_provider=None,
        camera_config=None
    ):
        self.camera = camera or Camera()

        self.detector = Detector()
        self.inference = Inference(
            self.detector,
            confidence=getattr(camera_config, "confidence", None)
        )

        self.tracking_service = TrackingService()
        self.object_manager = ObjectManager()

        self.behavior_service = BehaviorService(
            camera_id,
            zone_provider,
            camera_config
        )
        self.pose_estimator = PoseEstimator()
        self.action_recognition_service = ActionRecognitionService(
            camera_config
        )

        self.event_service = EventService()
        self.event_logger = EventLogger()

        self.risk_service = RiskService()

        self.alert_service = AlertService()
        self.alert_repository = AlertRepository()

        self.context_builder = ContextBuilder()

        self.vision_agent = VisionAgent()
        self.security_agent = SecurityAgent()
        self.notification_agent = NotificationAgent()

        self.decision_engine = DecisionEngine()
        self.security_officer = SecurityOfficer()
        self.timeline_engine = TimelineEngine()

        # Snapshot
        self.snapshot_service = SnapshotService()
        self.last_snapshot_time = 0.0
        self.snapshot_cooldown = 10

        self.visualizer = Visualizer(camera_id, zone_provider)

    def run(self):
        print("=" * 60)
        print("Security AI System")
        print("=" * 60)

        while True:
            ret, frame = self.camera.read()

            if not ret:
                print("Cannot read frame from camera.")
                break

            detections = self.inference.run(frame)

            tracked_detections = self.tracking_service.process(
                detections
            )

            tracked_objects = self.object_manager.update(
                tracked_detections
            )

            behavior_states = self.behavior_service.process(
                tracked_objects,
                frame.shape
            )

            pose_observations = self.pose_estimator.estimate(
                frame,
                tracked_objects
            )
            behavior_states = self.action_recognition_service.process(
                behavior_states,
                pose_observations,
                frame.shape
            )

            events = self.event_service.process(
                behavior_states
            )

            risk_states = self.risk_service.process(
                behavior_states
            )

            alerts = self.alert_service.process(
                risk_states
            )

            decisions = self.decision_engine.decide(
                risk_states
            )

            for alert in alerts:
                self.alert_repository.save(alert)

            self.event_logger.log(
                events,
                risk_states
            )

            output = self.visualizer.draw(
                frame,
                tracked_detections,
                behavior_states,
                risk_states,
                pose_observations
            )

            self._save_high_risk_snapshot(
                output,
                risk_states
            )

            cv2.imshow(
                WINDOW_NAME,
                output
            )

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or key == 27:
                break

        self.shutdown()

    def _save_high_risk_snapshot(
        self,
        frame,
        risk_states
    ):
        high_risk_items = [
            risk
            for risk in risk_states
            if risk.risk_level.value in {"high", "critical"}
        ]

        if not high_risk_items:
            return None

        now = time.time()

        if (
            now - self.last_snapshot_time
            < self.snapshot_cooldown
        ):
            return None

        highest_risk = max(
            high_risk_items,
            key=lambda item: getattr(item, "score", 0.0)
        )

        snapshot_path = self.snapshot_service.save(
            frame=frame,
            tracker_id=highest_risk.tracker_id,
            risk_level=highest_risk.risk_level.value
        )

        if snapshot_path:
            self.last_snapshot_time = now

            print(
                f"[SNAPSHOT] Saved: {snapshot_path}"
            )

        return snapshot_path

    def shutdown(self):
        self.camera.release()
        cv2.destroyAllWindows()
