from events.security_event import SecurityEvent
from events.event_type import EventType
from objects.object_type import ObjectType


class EventService:

    def process(self, behavior_states):
        events = []

        for state in behavior_states:
            event_type = EventType.UNKNOWN_OBJECT
            message = "Phát hiện đối tượng chưa xác định"

            if state.object_type == ObjectType.PERSON:
                action = getattr(state, "action", "normal")

                if action == "lying_still":
                    event_type = EventType.PERSON_LYING_STILL
                    message = "Phát hiện người nằm bất động"

                elif action == "fall_detected":
                    event_type = EventType.PERSON_FALL_DETECTED
                    message = "Phát hiện người té ngã"

                elif (
                    getattr(state, "suspected_fight", False)
                    and getattr(state, "fight_anchor", False)
                ):
                    event_type = EventType.POSSIBLE_FIGHT
                    message = "Phát hiện dấu hiệu nghi đánh nhau"

                elif getattr(state, "suspected_climbing", False):
                    event_type = EventType.POSSIBLE_CLIMBING
                    message = "Phát hiện dấu hiệu nghi leo trèo"

                elif state.in_restricted_zone:
                    event_type = EventType.PERSON_IN_RESTRICTED_ZONE
                    message = "Phát hiện người đi vào vùng cấm"

                elif getattr(state, "wrong_way", False):
                    event_type = EventType.PERSON_WRONG_WAY
                    message = "Phát hiện người di chuyển ngược chiều"

                elif (
                    getattr(state, "crowd_detected", False)
                    and getattr(state, "crowd_anchor", False)
                ):
                    event_type = EventType.CROWD_DETECTED
                    message = (
                        "Phát hiện tụ tập đông người: "
                        f"{getattr(state, 'crowd_size', 0)} người"
                    )

                elif state.status == "running":
                    event_type = EventType.PERSON_RUNNING
                    message = "Phát hiện người đang chạy"

                elif state.status == "standing_still":
                    event_type = EventType.PERSON_STANDING_LONG
                    message = "Phát hiện người đứng lâu"

                else:
                    event_type = EventType.PERSON_DETECTED
                    message = "Phát hiện người"

            elif state.object_type in [
                ObjectType.CAT,
                ObjectType.DOG,
                ObjectType.ANIMAL
            ]:
                event_type = EventType.ANIMAL_DETECTED
                message = "Phát hiện động vật"

            elif state.object_type in [
                ObjectType.BACKPACK,
                ObjectType.BAG,
                ObjectType.SUITCASE
            ]:
                if getattr(state, "unattended_object", False):
                    event_type = EventType.UNATTENDED_OBJECT
                    message = (
                        "Phát hiện hành lý không có người trông coi trong "
                        f"{getattr(state, 'unattended_duration', 0.0):.1f} giây"
                    )
                else:
                    event_type = EventType.BAG_DETECTED
                    message = "Phát hiện hành lý"

            elif state.object_type in [
                ObjectType.KNIFE,
                ObjectType.GUN,
                ObjectType.WEAPON
            ]:
                event_type = EventType.WEAPON_DETECTED
                message = "Phát hiện vũ khí"

            else:
                event_type = EventType.OBJECT_DETECTED
                message = "Phát hiện đối tượng"

            events.append(
                SecurityEvent(
                    tracker_id=state.tracker_id,
                    event_type=event_type,
                    object_type=state.object_type,
                    center=state.center,
                    duration=state.duration,
                    message=message
                )
            )

        return events
