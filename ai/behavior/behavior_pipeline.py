from behavior.analyzers.motion_analyzer import MotionAnalyzer
from behavior.analyzers.zone_analyzer import ZoneAnalyzer
from behavior.analyzers.loitering_analyzer import LoiteringAnalyzer


class BehaviorPipeline:

    def __init__(
        self,
        camera_id=None,
        zone_provider=None,
        thresholds=None
    ):
        self.analyzers = [
            MotionAnalyzer(thresholds),
            ZoneAnalyzer(camera_id, zone_provider),
            LoiteringAnalyzer(thresholds)
        ]

    def set_frame_shape(self, frame_shape):
        for analyzer in self.analyzers:
            if hasattr(analyzer, "set_frame_shape"):
                analyzer.set_frame_shape(frame_shape)

    def analyze(self, behavior_state, tracked_object):
        results = {}

        for analyzer in self.analyzers:
            analyzer_result = analyzer.analyze(
                behavior_state,
                tracked_object
            )

            results.update(analyzer_result)

            for key, value in analyzer_result.items():
                if hasattr(behavior_state, key):
                    setattr(behavior_state, key, value)

        return results
