from dataclasses import dataclass


@dataclass(frozen=True)
class BoundingBoxQuality:
    aspect_ratio: float
    area_ratio: float
    clipped: bool
    clipped_left: bool
    clipped_right: bool
    clipped_top: bool
    clipped_bottom: bool
    reliable: bool


def assess_bbox_quality(
    bbox,
    frame_width,
    frame_height,
    edge_margin_ratio=0.02,
    max_area_ratio=0.65
):
    if (
        bbox is None
        or frame_width is None
        or frame_height is None
        or frame_width <= 0
        or frame_height <= 0
    ):
        return BoundingBoxQuality(
            aspect_ratio=0.0,
            area_ratio=0.0,
            clipped=False,
            clipped_left=False,
            clipped_right=False,
            clipped_top=False,
            clipped_bottom=False,
            reliable=True
        )

    x1, y1, x2, y2 = (float(value) for value in bbox)
    width = max(0.0, x2 - x1)
    height = max(1.0, y2 - y1)
    horizontal_margin = frame_width * edge_margin_ratio
    vertical_margin = frame_height * edge_margin_ratio
    clipped_left = x1 <= horizontal_margin
    clipped_right = x2 >= frame_width - horizontal_margin
    clipped_top = y1 <= vertical_margin
    clipped_bottom = y2 >= frame_height - vertical_margin
    clipped = any(
        (
            clipped_left,
            clipped_right,
            clipped_top,
            clipped_bottom
        )
    )
    area_ratio = min(
        1.0,
        (width * height) / (frame_width * frame_height)
    )

    return BoundingBoxQuality(
        aspect_ratio=width / height,
        area_ratio=area_ratio,
        clipped=clipped,
        clipped_left=clipped_left,
        clipped_right=clipped_right,
        clipped_top=clipped_top,
        clipped_bottom=clipped_bottom,
        reliable=(not clipped and area_ratio <= max_area_ratio)
    )
