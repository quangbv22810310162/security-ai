from behavior.behavior_pipeline import BehaviorPipeline
from behavior.behavior_state import BehaviorState
from behavior.scene_behavior_analyzer import SceneBehaviorAnalyzer


class BehaviorService:

    def __init__(
        self,
        camera_id=None,
        zone_provider=None,
        thresholds=None
    ):
        self.pipeline = BehaviorPipeline(
            camera_id,
            zone_provider,
            thresholds
        )
        self.scene_analyzer = SceneBehaviorAnalyzer(thresholds)

    def process(self, tracked_objects, frame_shape=None, now=None):

        self.pipeline.set_frame_shape(frame_shape)

        behavior_states = []

        for obj in tracked_objects:

            behavior_state = BehaviorState(

                tracker_id=obj.tracker_id,

                class_id=obj.class_id,

                object_type=obj.object_type,

                confidence=obj.confidence,

                center=obj.center,

                history=obj.history.copy(),

                first_seen=obj.first_seen,

                last_seen=obj.last_seen,

                duration=obj.duration,

                speed=obj.speed,

                avg_speed=obj.avg_speed,

                normalized_speed=obj.normalized_speed,

                normalized_avg_speed=obj.normalized_avg_speed,

                motion_scale=obj.motion_scale,

                running_count=obj.running_count,

                standing_count=obj.standing_count,

                in_restricted_zone=obj.in_restricted_zone,

                in_safe_lying_zone=obj.in_safe_lying_zone,

                on_support_surface=obj.on_support_surface,

                support_surface_type=obj.support_surface_type,

                support_overlap_ratio=obj.support_overlap_ratio,

                is_loitering=obj.is_loitering,

                status=obj.status,

                bbox=obj.bbox
            )

            result = self.pipeline.analyze(
                behavior_state,
                obj
            )

            for key, value in result.items():

                setattr(obj, key, value)

                if hasattr(behavior_state, key):
                    setattr(
                        behavior_state,
                        key,
                        value
                    )

            behavior_states.append(
                behavior_state
            )

        self.scene_analyzer.process(
            behavior_states,
            frame_shape,
            now
        )
        tracked_by_id = {
            tracked_object.tracker_id: tracked_object
            for tracked_object in tracked_objects
        }

        for state in behavior_states:
            tracked_object = tracked_by_id.get(state.tracker_id)

            if tracked_object is None:
                continue

            for key in (
                "status",
                "on_support_surface",
                "support_surface_type",
                "support_overlap_ratio",
                "in_climb_zone",
                "wrong_way",
                "crowd_detected",
                "crowd_anchor",
                "crowd_size",
                "unattended_object",
                "unattended_duration",
                "suspected_fight",
                "fight_anchor",
                "suspected_climbing"
            ):
                setattr(tracked_object, key, getattr(state, key))

        return behavior_states
