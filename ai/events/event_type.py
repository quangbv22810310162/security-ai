from enum import Enum


class EventType(Enum):
    PERSON_DETECTED = "person_detected"
    ANIMAL_DETECTED = "animal_detected"
    OBJECT_DETECTED = "object_detected"

    PERSON_RUNNING = "person_running"
    PERSON_STANDING_LONG = "person_standing_long"
    PERSON_IN_RESTRICTED_ZONE = "person_in_restricted_zone"
    PERSON_FALL_DETECTED = "person_fall_detected"
    PERSON_LYING_STILL = "person_lying_still"

    BAG_DETECTED = "bag_detected"
    WEAPON_DETECTED = "weapon_detected"

    UNKNOWN_OBJECT = "unknown_object"
