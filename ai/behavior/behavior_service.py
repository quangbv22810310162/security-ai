from behavior.behavior_pipeline import BehaviorPipeline
from behavior.behavior_state import BehaviorState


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

    def process(self, tracked_objects, frame_shape=None):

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

                running_count=obj.running_count,

                standing_count=obj.standing_count,

                in_restricted_zone=obj.in_restricted_zone,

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

        return behavior_states
