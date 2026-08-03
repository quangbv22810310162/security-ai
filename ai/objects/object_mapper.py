from objects.object_type import ObjectType
from settings.app_settings import AppSettings


class ObjectMapper:

    COCO_MAP = {
        0: ObjectType.PERSON,

        1: ObjectType.BICYCLE,
        2: ObjectType.CAR,
        3: ObjectType.MOTORBIKE,
        5: ObjectType.BUS,
        7: ObjectType.TRUCK,

        15: ObjectType.CAT,
        16: ObjectType.DOG,

        24: ObjectType.BACKPACK,
        26: ObjectType.BAG,
        28: ObjectType.SUITCASE,

        43: ObjectType.KNIFE,

        56: ObjectType.CHAIR,
        57: ObjectType.COUCH,
        59: ObjectType.BED,

        67: ObjectType.PHONE,
        63: ObjectType.LAPTOP,
    }

    @classmethod
    def map_coco(cls, class_id: int) -> ObjectType:
        class_id = int(class_id)

        if class_id in AppSettings.GUN_CLASS_IDS:
            return ObjectType.GUN

        if class_id in AppSettings.WEAPON_CLASS_IDS:
            return ObjectType.WEAPON

        if class_id in AppSettings.KNIFE_CLASS_IDS:
            return ObjectType.KNIFE

        return cls.COCO_MAP.get(
            class_id,
            ObjectType.UNKNOWN
        )
