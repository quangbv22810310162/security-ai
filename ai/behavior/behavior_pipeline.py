from behavior.analyzers.motion_analyzer import MotionAnalyzer
from behavior.analyzers.zone_analyzer import ZoneAnalyzer
from behavior.analyzers.loitering_analyzer import LoiteringAnalyzer


class BehaviorPipeline:

    def __init__(self):
        self.analyzers = [
            MotionAnalyzer(),
            ZoneAnalyzer(),
            LoiteringAnalyzer()
        ]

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