from events.security_event import SecurityEvent
from events.event_type import EventType
from objects.object_type import ObjectType


class EventService:

    def process(self, behavior_states):
        events = []

        for state in behavior_states:
            event_type = EventType.UNKNOWN_OBJECT
            message = "Unknown object detected"

            if state.object_type == ObjectType.PERSON:
                action = getattr(state, "action", "normal")

                if action == "lying_still":
                    event_type = EventType.PERSON_LYING_STILL
                    message = "Person is lying still"

                elif action == "fall_detected":
                    event_type = EventType.PERSON_FALL_DETECTED
                    message = "Person fall detected"

                elif state.in_restricted_zone:
                    event_type = EventType.PERSON_IN_RESTRICTED_ZONE
                    message = "Person entered restricted zone"

                elif state.status == "running":
                    event_type = EventType.PERSON_RUNNING
                    message = "Person is running"

                elif state.status == "standing_still":
                    event_type = EventType.PERSON_STANDING_LONG
                    message = "Person is standing for a long time"

                else:
                    event_type = EventType.PERSON_DETECTED
                    message = "Person detected"

            elif state.object_type in [
                ObjectType.CAT,
                ObjectType.DOG,
                ObjectType.ANIMAL
            ]:
                event_type = EventType.ANIMAL_DETECTED
                message = "Animal detected"

            elif state.object_type in [
                ObjectType.BACKPACK,
                ObjectType.BAG,
                ObjectType.SUITCASE
            ]:
                event_type = EventType.BAG_DETECTED
                message = "Bag detected"

            elif state.object_type in [
                ObjectType.KNIFE,
                ObjectType.GUN,
                ObjectType.WEAPON
            ]:
                event_type = EventType.WEAPON_DETECTED
                message = "Weapon detected"

            else:
                event_type = EventType.OBJECT_DETECTED
                message = "Object detected"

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
