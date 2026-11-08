"""Honor explicit room exceptions using only current-turn status observations."""

import re
import unicodedata


def blocked_light(action, item, observations):
    args = action.get("arguments", {})
    if (
        action.get("name") != "smart_home.light_set"
        or not isinstance(args, dict)
        or args.get("power") != "off"
    ):
        return None
    request = item.get("request", "")
    if not isinstance(request, str) or any(c in request for c in '"“”«»'):
        return None
    text = " ".join(unicodedata.normalize("NFC", request.casefold()).split())
    if not all(
        re.search(pattern, text)
        for pattern in (r"\btắt\b", r"\bđèn\b", r"\b(?:hết|tất cả)\b")
    ):
        return None
    if re.search(r"\b(?:à nhầm|đừng tắt hết|không tắt|khỏi tắt|thôi đừng)\b", text):
        return None
    # Parse only the room-exception clause, stopping before an independent action.
    match = re.search(r"\bphòng nào\b([^,.!?;]*?)(?=\brồi\b|[,.!?;]|$)", text)
    if not match:
        return None
    clause = match.group(1)
    if not re.search(r"\b(?:để (?:nguyên|(?:cái )?đèn)|chừa (?:lại|đèn))\b", clause):
        return None
    fan = bool(
        re.search(
            r"\b(?:(?:đang )?(?:bật|mở) quạt|quạt (?:đang|còn) (?:quay|chạy|bật|mở))\b",
            clause,
        )
    )
    climate = bool(
        re.search(
            r"\b(?:(?:đang )?(?:bật|mở) (?:điều hoà|điều hòa|máy lạnh)|(?:điều hoà|điều hòa|máy lạnh) (?:đang|còn) (?:chạy|bật|mở))\b",
            clause,
        )
    )
    if fan == climate or re.search(r"\b(?:không|chưa|hỏng)\b", clause):
        return None
    status = None
    for call, result in reversed(observations):
        name = call.get("name", "")
        if name == "smart_home.get_status":
            status = result
            break
        if name.startswith("smart_home.") and name != "smart_home.light_set":
            return None  # An intervening mutation may invalidate the condition.
    if not isinstance(status, dict) or status.get("ok") is not True:
        return None
    devices = status.get("devices")
    if not isinstance(devices, list):
        return None
    ids = [d.get("id") for d in devices if isinstance(d, dict)]
    if (
        len(ids) != len(devices)
        or not all(isinstance(i, str) and i for i in ids)
        or len(ids) != len(set(ids))
    ):
        return None
    targets = [
        d
        for d in devices
        if isinstance(d, dict) and d.get("id") == args.get("device_id")
    ]
    if len(targets) != 1 or targets[0].get("type") != "light":
        return None
    light = targets[0]
    if (
        not isinstance(light.get("room"), str)
        or not light["room"]
        or type(light.get("floor")) is not int
    ):
        return None
    for device in devices:
        if (
            not isinstance(device, dict)
            or device.get("room") != light["room"]
            or device.get("floor") != light["floor"]
        ):
            continue
        state = device.get("state", {})
        if not isinstance(state, dict):
            continue
        active = (
            fan and device.get("type") == "fan" and state.get("power") == "on"
        ) or (
            climate
            and device.get("type") == "climate"
            and state.get("mode") in {"cool", "heat", "auto", "dry", "fan"}
        )
        if active:
            return {
                "reason": "explicit_room_exception",
                "device_id": light["id"],
                "condition_device_id": device.get("id"),
                "room": light["room"],
                "floor": light["floor"],
            }
    return None
