import re


RISK_LABELS = {
    "none": "KHÔNG",
    "low": "THẤP",
    "medium": "TRUNG BÌNH",
    "high": "CAO",
    "critical": "NGHIÊM TRỌNG"
}

OBJECT_LABELS = {
    "person": "Người",
    "cat": "Mèo",
    "dog": "Chó",
    "animal": "Động vật",
    "car": "Ô tô",
    "motorbike": "Xe máy",
    "bicycle": "Xe đạp",
    "bus": "Xe buýt",
    "truck": "Xe tải",
    "vehicle": "Phương tiện",
    "backpack": "Ba lô",
    "bag": "Túi xách",
    "suitcase": "Va li",
    "knife": "Dao",
    "gun": "Súng",
    "weapon": "Vũ khí",
    "phone": "Điện thoại",
    "laptop": "Máy tính xách tay",
    "unknown": "Không xác định"
}

STATUS_LABELS = {
    "normal": "Bình thường",
    "moving": "Đang di chuyển",
    "running": "Đang chạy",
    "standing": "Đang đứng",
    "standing_still": "Đứng lâu",
    "lying_still": "Nằm bất động",
    "fall_detected": "Té ngã",
    "wrong_way": "Đi ngược chiều",
    "crowd_member": "Trong nhóm đông người",
    "possible_fight": "Nghi đánh nhau",
    "possible_climbing": "Nghi leo trèo",
    "unattended_object": "Hành lý không người trông coi",
    "stationary": "Đứng yên",
    "detected": "Đã phát hiện",
    "unknown": "Không xác định"
}

ACTION_LABELS = {
    "emergency_alert": "Cảnh báo khẩn cấp",
    "send_alert": "Gửi cảnh báo",
    "log_only": "Chỉ ghi nhận",
    "monitor": "Tiếp tục giám sát",
    "verify": "Xác minh hiện trường",
    "dispatch_security": "Điều nhân viên an ninh",
    "no_action": "Không cần hành động",
    "ignore": "Bỏ qua"
}

ALERT_STATUS_LABELS = {
    "created": "được tạo",
    "updated": "được cập nhật",
    "resolved": "đã được xử lý"
}

EVENT_LABELS = {
    "person_detected": "Phát hiện người",
    "animal_detected": "Phát hiện động vật",
    "object_detected": "Phát hiện đối tượng",
    "person_running": "Phát hiện người đang chạy",
    "person_standing_long": "Phát hiện người đứng lâu",
    "person_in_restricted_zone": "Phát hiện người đi vào vùng cấm",
    "person_fall_detected": "Phát hiện người té ngã",
    "person_lying_still": "Phát hiện người nằm bất động",
    "person_wrong_way": "Phát hiện người đi ngược chiều",
    "crowd_detected": "Phát hiện tụ tập đông người",
    "possible_fight": "Phát hiện dấu hiệu nghi đánh nhau",
    "possible_climbing": "Phát hiện dấu hiệu nghi leo trèo",
    "bag_detected": "Phát hiện hành lý",
    "unattended_object": "Phát hiện hành lý không người trông coi",
    "weapon_detected": "Phát hiện vũ khí",
    "unknown_object": "Phát hiện đối tượng chưa xác định"
}


def _key(value):
    raw = getattr(value, "value", value)
    return str(raw or "").strip().lower()


def risk_label(value):
    key = _key(value)
    return RISK_LABELS.get(key, str(value or "KHÔNG XÁC ĐỊNH").upper())


def object_label(value):
    key = _key(value)
    return OBJECT_LABELS.get(key, str(value or "Không xác định"))


def status_label(value):
    key = _key(value)
    return STATUS_LABELS.get(key, translate_legacy_text(value))


def action_label(value):
    key = _key(value)
    return ACTION_LABELS.get(key, translate_legacy_text(value))


def alert_status_label(value):
    key = _key(value)
    return ALERT_STATUS_LABELS.get(key, translate_legacy_text(value))


def event_label(value):
    key = _key(value)
    return EVENT_LABELS.get(key, translate_legacy_text(value))


LEGACY_REPLACEMENTS = (
    (
        "Verify a possible medical emergency immediately. Contact on-site "
        "security or emergency support and keep the camera view under "
        "continuous observation.",
        "Xác minh ngay tình huống khẩn cấp y tế có thể xảy ra. Liên hệ nhân "
        "viên an ninh tại chỗ hoặc lực lượng hỗ trợ khẩn cấp và duy trì giám "
        "sát liên tục qua camera."
    ),
    (
        "Immediate verification is recommended. Security personnel should "
        "check the restricted area and confirm whether the access is "
        "authorized.",
        "Cần xác minh ngay. Nhân viên an ninh nên kiểm tra khu vực cấm và xác "
        "nhận người này có được phép ra vào hay không."
    ),
    (
        "Continue monitoring the subject. Escalate if the behavior continues "
        "or if the person enters a protected zone.",
        "Tiếp tục giám sát đối tượng. Nâng mức xử lý nếu hành vi kéo dài hoặc "
        "người này đi vào khu vực được bảo vệ."
    ),
    (
        "No immediate intervention is required. Continue passive monitoring.",
        "Chưa cần can thiệp ngay. Tiếp tục giám sát thụ động."
    ),
    (
        "Immediate attention is recommended. Security personnel should "
        "verify the scene.",
        "Khuyến nghị xử lý ngay. Nhân viên an ninh cần xác minh hiện trường."
    ),
    ("Verify a possible medical emergency immediately.",
     "Xác minh ngay tình huống khẩn cấp y tế có thể xảy ra."),
    ("No person is currently visible.",
     "Hiện không phát hiện người trong khu vực giám sát."),
    ("Person is standing for a long time", "Người đã đứng lâu"),
    ("Person standing for a long time", "Người đã đứng lâu"),
    ("Person entered restricted zone", "Người đi vào vùng cấm"),
    ("Person is lying still", "Người đang nằm bất động"),
    ("Person fall detected", "Phát hiện người té ngã"),
    ("Person is running", "Người đang chạy"),
    ("Person detected", "Phát hiện người"),
    ("Animal detected", "Phát hiện động vật"),
    ("Bag detected", "Phát hiện hành lý"),
    ("Weapon detected", "Phát hiện vũ khí"),
    ("Unknown object detected", "Phát hiện đối tượng chưa xác định"),
    ("Object detected", "Phát hiện đối tượng"),
    ("Normal person", "Người có trạng thái bình thường"),
    ("No risk", "Không có rủi ro"),
    ("No security state available.", "Chưa có dữ liệu giám sát an ninh."),
    ("No security state available", "Chưa có dữ liệu giám sát an ninh"),
    ("Alert created", "Cảnh báo được tạo"),
    ("Alert updated", "Cảnh báo được cập nhật"),
    ("Alert resolved", "Cảnh báo đã được xử lý")
)


LEGACY_PATTERNS = (
    (
        re.compile(r"(\d+) person\(s\) are currently visible\.", re.I),
        lambda match: (
            f"Hiện phát hiện {match.group(1)} người trong khu vực giám sát."
        )
    ),
    (
        re.compile(
            r"(\d+) animal\(s\) are visible and currently treated as "
            r"non-threatening\.",
            re.I
        ),
        lambda match: (
            f"Hiện phát hiện {match.group(1)} động vật và chưa ghi nhận nguy cơ."
        )
    ),
    (
        re.compile(
            r"Person ID (\d+) is inside the restricted zone for "
            r"approximately ([\d.]+) seconds\.",
            re.I
        ),
        lambda match: (
            f"Người có ID {match.group(1)} đã ở trong vùng cấm khoảng "
            f"{match.group(2)} giây."
        )
    ),
    (
        re.compile(
            r"Person ID (\d+) has been lying still for approximately "
            r"([\d.]+) seconds\.",
            re.I
        ),
        lambda match: (
            f"Người có ID {match.group(1)} đã nằm bất động khoảng "
            f"{match.group(2)} giây."
        )
    ),
    (
        re.compile(r"Person is lying still for ([\d.]+) seconds", re.I),
        lambda match: f"Người đã nằm bất động trong {match.group(1)} giây"
    ),
    (
        re.compile(r"Running behavior detected for ID\(s\): ([^.]+)\.", re.I),
        lambda match: f"Phát hiện hành vi chạy ở ID: {match.group(1)}."
    ),
    (
        re.compile(r"Loitering behavior detected for ID\(s\): ([^.]+)\.", re.I),
        lambda match: f"Phát hiện hành vi lang thang ở ID: {match.group(1)}."
    ),
    (
        re.compile(r"Fall detected for person ID\(s\): ([^.]+)\.", re.I),
        lambda match: f"Phát hiện té ngã ở người có ID: {match.group(1)}."
    ),
    (
        re.compile(r"The latest alert was: (.+?)\.", re.I),
        lambda match: (
            f"Cảnh báo mới nhất: {translate_legacy_text(match.group(1))}."
        )
    ),
    (
        re.compile(r"Risk changed to ([a-z_]+)", re.I),
        lambda match: f"Mức rủi ro chuyển thành {risk_label(match.group(1))}"
    ),
    (
        re.compile(r"Decision: ([a-z_]+)", re.I),
        lambda match: f"Quyết định: {action_label(match.group(1))}"
    )
)


def translate_legacy_text(value):
    text = str(value or "")

    for pattern, replacement in LEGACY_PATTERNS:
        text = pattern.sub(replacement, text)

    for english, vietnamese in LEGACY_REPLACEMENTS:
        text = text.replace(english, vietnamese)

    return text
