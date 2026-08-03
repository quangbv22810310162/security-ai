import re


REQUEST_HEADERS = {
    "accept",
    "accept-language",
    "content-type",
    "cookie",
    "origin",
    "referer",
    "user-agent"
}
RESPONSE_EXCLUDED_HEADERS = {
    "connection",
    "content-encoding",
    "content-length",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade"
}


def response_header(name, value, upstream_origin, local_origin):
    if name.lower() == "location":
        return value.replace(upstream_origin, local_origin)

    if name.lower() == "set-cookie":
        return re.sub(
            r";\s*Domain=[^;]+",
            "",
            value,
            flags=re.IGNORECASE
        )

    return value


def without_cookies(value, excluded_names):
    excluded = {
        str(name or "").strip().lower()
        for name in excluded_names
        if str(name or "").strip()
    }
    kept = []

    for item in str(value or "").split(";"):
        item = item.strip()

        if not item:
            continue

        name = item.split("=", 1)[0].strip().lower()

        if name not in excluded:
            kept.append(item)

    return "; ".join(kept)
