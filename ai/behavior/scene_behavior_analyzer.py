import math
import time

from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class SceneBehaviorAnalyzer:

    baggage_types = {
        ObjectType.BACKPACK,
        ObjectType.BAG,
        ObjectType.SUITCASE
    }
    support_surface_types = {
        ObjectType.COUCH,
        ObjectType.BED
    }

    def __init__(self, thresholds=None):
        self.crowd_count_threshold = int(getattr(
            thresholds,
            "crowd_count_threshold",
            AppSettings.CROWD_COUNT_THRESHOLD
        ))
        self.crowd_confirmation_seconds = float(getattr(
            thresholds,
            "crowd_confirmation_seconds",
            AppSettings.CROWD_CONFIRMATION_SECONDS
        ))
        self.wrong_way_direction_x = float(getattr(
            thresholds,
            "wrong_way_direction_x",
            AppSettings.WRONG_WAY_DIRECTION_X
        ))
        self.wrong_way_direction_y = float(getattr(
            thresholds,
            "wrong_way_direction_y",
            AppSettings.WRONG_WAY_DIRECTION_Y
        ))
        self.wrong_way_min_displacement_ratio = float(getattr(
            thresholds,
            "wrong_way_min_displacement_ratio",
            AppSettings.WRONG_WAY_MIN_DISPLACEMENT_RATIO
        ))
        self.wrong_way_confirmation_seconds = float(getattr(
            thresholds,
            "wrong_way_confirmation_seconds",
            AppSettings.WRONG_WAY_CONFIRMATION_SECONDS
        ))
        self.unattended_object_seconds = float(getattr(
            thresholds,
            "unattended_object_seconds",
            AppSettings.UNATTENDED_OBJECT_SECONDS
        ))
        self.unattended_person_distance_ratio = float(getattr(
            thresholds,
            "unattended_person_distance_ratio",
            AppSettings.UNATTENDED_PERSON_DISTANCE_RATIO
        ))
        self.unattended_max_speed_threshold = float(getattr(
            thresholds,
            "unattended_max_speed_threshold",
            AppSettings.UNATTENDED_MAX_SPEED_THRESHOLD
        ))
        self.fight_distance_ratio = float(getattr(
            thresholds,
            "fight_distance_ratio",
            AppSettings.FIGHT_DISTANCE_RATIO
        ))
        self.fight_speed_threshold = float(getattr(
            thresholds,
            "fight_speed_threshold",
            AppSettings.FIGHT_SPEED_THRESHOLD
        ))
        self.fight_confirmation_seconds = float(getattr(
            thresholds,
            "fight_confirmation_seconds",
            AppSettings.FIGHT_CONFIRMATION_SECONDS
        ))
        self.climbing_vertical_ratio = float(getattr(
            thresholds,
            "climbing_vertical_ratio",
            AppSettings.CLIMBING_VERTICAL_RATIO
        ))
        self.climbing_confirmation_seconds = float(getattr(
            thresholds,
            "climbing_confirmation_seconds",
            AppSettings.CLIMBING_CONFIRMATION_SECONDS
        ))
        self.support_surface_overlap_ratio = float(getattr(
            thresholds,
            "support_surface_overlap_ratio",
            AppSettings.SUPPORT_SURFACE_OVERLAP_RATIO
        ))
        self.support_surface_confirmation_seconds = float(getattr(
            thresholds,
            "support_surface_confirmation_seconds",
            AppSettings.SUPPORT_SURFACE_CONFIRMATION_SECONDS
        ))
        self.support_surface_missing_grace_seconds = float(getattr(
            thresholds,
            "support_surface_missing_grace_seconds",
            AppSettings.SUPPORT_SURFACE_MISSING_GRACE_SECONDS
        ))
        self.crowd_since = None
        self.wrong_way_since = {}
        self.unattended_since = {}
        self.fight_since = {}
        self.climbing_since = {}
        self.support_surface_presence = {}

    def process(self, behavior_states, frame_shape=None, now=None):
        now = time.time() if now is None else float(now)
        frame_height, frame_width = self._frame_size(frame_shape)
        persons = [
            state
            for state in behavior_states
            if state.object_type == ObjectType.PERSON
        ]
        baggage = [
            state
            for state in behavior_states
            if state.object_type in self.baggage_types
        ]
        support_surfaces = [
            state
            for state in behavior_states
            if state.object_type in self.support_surface_types
        ]

        self._reset_flags(behavior_states)
        self._analyze_support_surfaces(
            persons,
            support_surfaces,
            now
        )
        self._analyze_crowd(persons, now)
        self._analyze_wrong_way(persons, frame_width, frame_height, now)
        self._analyze_fighting(persons, frame_width, frame_height, now)
        self._analyze_climbing(persons, frame_height, now)
        self._analyze_unattended_baggage(
            baggage,
            persons,
            frame_width,
            frame_height,
            now
        )
        self._cleanup(persons, baggage)
        self._apply_status(behavior_states)
        return behavior_states

    @staticmethod
    def _frame_size(frame_shape):
        if frame_shape is None or len(frame_shape) < 2:
            return 1.0, 1.0

        return max(1.0, float(frame_shape[0])), max(
            1.0,
            float(frame_shape[1])
        )

    @staticmethod
    def _reset_flags(states):
        for state in states:
            state.wrong_way = False
            state.crowd_detected = False
            state.crowd_anchor = False
            state.crowd_size = 0
            state.unattended_object = False
            state.unattended_duration = 0.0
            state.suspected_fight = False
            state.fight_anchor = False
            state.suspected_climbing = False
            state.on_support_surface = False
            state.support_surface_type = None
            state.support_overlap_ratio = 0.0

    def _analyze_support_surfaces(
        self,
        persons,
        support_surfaces,
        now
    ):
        active_surface_ids = set()

        for surface in support_surfaces:
            active_surface_ids.add(surface.tracker_id)
            presence = self.support_surface_presence.setdefault(
                surface.tracker_id,
                {
                    "first_seen": now,
                    "last_seen": now
                }
            )
            presence["last_seen"] = now

        for tracker_id, presence in list(
            self.support_surface_presence.items()
        ):
            if tracker_id in active_surface_ids:
                continue

            if (
                now - presence["last_seen"]
                > self.support_surface_missing_grace_seconds
            ):
                self.support_surface_presence.pop(tracker_id, None)

        confirmed_surfaces = [
            surface
            for surface in support_surfaces
            if now - self.support_surface_presence[
                surface.tracker_id
            ]["first_seen"]
            >= self.support_surface_confirmation_seconds
        ]

        for person in persons:
            best_surface = None
            best_overlap = 0.0

            for surface in confirmed_surfaces:
                overlap = self._intersection_over_first(
                    person.bbox,
                    surface.bbox
                )

                if overlap > best_overlap:
                    best_overlap = overlap
                    best_surface = surface

            if (
                best_surface is None
                or best_overlap < self.support_surface_overlap_ratio
            ):
                continue

            person.on_support_surface = True
            person.support_surface_type = best_surface.object_type.value
            person.support_overlap_ratio = round(best_overlap, 4)

    @staticmethod
    def _intersection_over_first(first_bbox, second_bbox):
        first_x1, first_y1, first_x2, first_y2 = (
            float(value)
            for value in first_bbox
        )
        second_x1, second_y1, second_x2, second_y2 = (
            float(value)
            for value in second_bbox
        )
        intersection_width = max(
            0.0,
            min(first_x2, second_x2) - max(first_x1, second_x1)
        )
        intersection_height = max(
            0.0,
            min(first_y2, second_y2) - max(first_y1, second_y1)
        )
        first_area = max(
            1.0,
            (first_x2 - first_x1) * (first_y2 - first_y1)
        )
        return intersection_width * intersection_height / first_area

    def _analyze_crowd(self, persons, now):
        if len(persons) < self.crowd_count_threshold:
            self.crowd_since = None
            return

        if self.crowd_since is None:
            self.crowd_since = now

        if now - self.crowd_since < self.crowd_confirmation_seconds:
            return

        anchor_id = min(state.tracker_id for state in persons)

        for state in persons:
            state.crowd_detected = True
            state.crowd_anchor = state.tracker_id == anchor_id
            state.crowd_size = len(persons)

    def _analyze_wrong_way(
        self,
        persons,
        frame_width,
        frame_height,
        now
    ):
        direction_length = math.hypot(
            self.wrong_way_direction_x,
            self.wrong_way_direction_y
        )

        if direction_length <= 1e-9:
            self.wrong_way_since.clear()
            return

        direction_x = self.wrong_way_direction_x / direction_length
        direction_y = self.wrong_way_direction_y / direction_length

        for state in persons:
            history = getattr(state, "history", [])

            if len(history) < 2:
                self.wrong_way_since.pop(state.tracker_id, None)
                continue

            start_x, start_y = history[0]
            end_x, end_y = history[-1]
            displacement_x = (end_x - start_x) / frame_width
            displacement_y = (end_y - start_y) / frame_height
            projection = (
                displacement_x * direction_x
                + displacement_y * direction_y
            )
            candidate = projection <= -self.wrong_way_min_displacement_ratio

            if not candidate:
                self.wrong_way_since.pop(state.tracker_id, None)
                continue

            since = self.wrong_way_since.setdefault(state.tracker_id, now)

            if now - since >= self.wrong_way_confirmation_seconds:
                state.wrong_way = True

    def _analyze_fighting(
        self,
        persons,
        frame_width,
        frame_height,
        now
    ):
        frame_diagonal = math.hypot(frame_width, frame_height)
        active_pairs = set()
        confirmed_ids = set()

        for index, first in enumerate(persons):
            for second in persons[index + 1:]:
                pair = tuple(sorted((first.tracker_id, second.tracker_id)))
                distance = math.dist(first.center, second.center) / frame_diagonal
                first_speed = max(
                    getattr(first, "normalized_speed", 0.0),
                    getattr(first, "normalized_avg_speed", 0.0)
                )
                second_speed = max(
                    getattr(second, "normalized_speed", 0.0),
                    getattr(second, "normalized_avg_speed", 0.0)
                )
                candidate = (
                    distance <= self.fight_distance_ratio
                    and first_speed >= self.fight_speed_threshold
                    and second_speed >= self.fight_speed_threshold
                )

                if not candidate:
                    self.fight_since.pop(pair, None)
                    continue

                active_pairs.add(pair)
                since = self.fight_since.setdefault(pair, now)

                if now - since < self.fight_confirmation_seconds:
                    continue

                confirmed_ids.update(pair)

        for pair in list(self.fight_since):
            if pair not in active_pairs:
                self.fight_since.pop(pair, None)

        if not confirmed_ids:
            return

        anchor_id = min(confirmed_ids)

        for state in persons:
            if state.tracker_id not in confirmed_ids:
                continue

            state.suspected_fight = True
            state.fight_anchor = state.tracker_id == anchor_id

    def _analyze_climbing(self, persons, frame_height, now):
        for state in persons:
            history = getattr(state, "history", [])
            candidate = False

            if getattr(state, "in_climb_zone", False) and len(history) >= 2:
                vertical_gain = (history[0][1] - history[-1][1]) / frame_height
                bbox = getattr(state, "bbox", (0, 0, 0, 0))
                bbox_width = max(1.0, float(bbox[2]) - float(bbox[0]))
                bbox_height = max(1.0, float(bbox[3]) - float(bbox[1]))
                candidate = (
                    vertical_gain >= self.climbing_vertical_ratio
                    and bbox_height > bbox_width
                )

            if not candidate:
                self.climbing_since.pop(state.tracker_id, None)
                continue

            since = self.climbing_since.setdefault(state.tracker_id, now)

            if now - since >= self.climbing_confirmation_seconds:
                state.suspected_climbing = True

    def _analyze_unattended_baggage(
        self,
        baggage,
        persons,
        frame_width,
        frame_height,
        now
    ):
        frame_diagonal = math.hypot(frame_width, frame_height)

        for state in baggage:
            speed = max(
                getattr(state, "normalized_speed", 0.0),
                getattr(state, "normalized_avg_speed", 0.0)
            )
            nearest_person = min(
                (
                    math.dist(state.center, person.center) / frame_diagonal
                    for person in persons
                ),
                default=1.0
            )
            candidate = (
                speed <= self.unattended_max_speed_threshold
                and nearest_person > self.unattended_person_distance_ratio
            )

            if not candidate:
                self.unattended_since.pop(state.tracker_id, None)
                continue

            since = self.unattended_since.setdefault(state.tracker_id, now)
            duration = now - since

            if duration >= self.unattended_object_seconds:
                state.unattended_object = True
                state.unattended_duration = duration

    def _cleanup(self, persons, baggage):
        person_ids = {state.tracker_id for state in persons}
        baggage_ids = {state.tracker_id for state in baggage}

        for tracker_id in list(self.wrong_way_since):
            if tracker_id not in person_ids:
                self.wrong_way_since.pop(tracker_id, None)

        for tracker_id in list(self.climbing_since):
            if tracker_id not in person_ids:
                self.climbing_since.pop(tracker_id, None)

        for tracker_id in list(self.unattended_since):
            if tracker_id not in baggage_ids:
                self.unattended_since.pop(tracker_id, None)

    @staticmethod
    def _apply_status(states):
        for state in states:
            if state.suspected_fight:
                state.status = "possible_fight"
            elif state.suspected_climbing:
                state.status = "possible_climbing"
            elif state.wrong_way:
                state.status = "wrong_way"
            elif state.unattended_object:
                state.status = "unattended_object"
            elif state.crowd_detected and state.status == "normal":
                state.status = "crowd_member"
