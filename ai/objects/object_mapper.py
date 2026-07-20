from objects.object_type import ObjectType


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

        67: ObjectType.PHONE,
        63: ObjectType.LAPTOP,
    }

    @classmethod
    def map_coco(cls, class_id: int) -> ObjectType:
        return cls.COCO_MAP.get(
            int(class_id),
            ObjectType.UNKNOWN
        )
