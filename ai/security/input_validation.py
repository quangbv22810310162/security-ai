import re
import unicodedata

from pydantic import BaseModel, ConfigDict


BIDI_CONTROL_PATTERN = re.compile(r"[\u202a-\u202e\u2066-\u2069]")


class StrictRequestModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True
    )


def clean_single_line(value, allow_empty=False):
    normalized = _normalized_text(value).strip()

    if not allow_empty and not normalized:
        raise ValueError("Giá trị không được để trống.")

    if "\n" in normalized or "\r" in normalized:
        raise ValueError("Giá trị phải nằm trên một dòng.")

    _reject_unsafe_controls(normalized, allow_newlines=False)
    return normalized


def clean_multiline(value, allow_empty=False):
    normalized = _normalized_text(value).strip()

    if not allow_empty and not normalized:
        raise ValueError("Giá trị không được để trống.")

    _reject_unsafe_controls(normalized, allow_newlines=True)
    return normalized


def validate_secret_value(value):
    if not isinstance(value, str):
        raise ValueError("Giá trị bí mật phải là chuỗi.")

    _reject_unsafe_controls(value, allow_newlines=False)
    return value


def _normalized_text(value):
    if not isinstance(value, str):
        raise ValueError("Giá trị phải là chuỗi.")

    return unicodedata.normalize("NFKC", value)


def _reject_unsafe_controls(value, allow_newlines):
    if BIDI_CONTROL_PATTERN.search(value):
        raise ValueError("Giá trị chứa ký tự điều khiển không an toàn.")

    for character in value:
        if character in {"\n", "\r", "\t"} and allow_newlines:
            continue

        if unicodedata.category(character) == "Cc":
            raise ValueError("Giá trị chứa ký tự điều khiển không an toàn.")
