"""scene.json (metres; x right, y forward, z up) to Unreal (cm; X forward, Y right, Z up). No Unreal dependency."""


def to_unreal(v) -> tuple:
    x, y, z = (float(c) for c in v)
    return (y * 100.0, x * 100.0, z * 100.0)


def to_unreal_dir(v) -> tuple:
    x, y, z = (float(c) for c in v)
    return (y, x, z)


def part_transform(part: dict) -> tuple:
    """(location in cm, scale for the engine's 100 cm cube, whose pivot is its centre)."""
    sx, sy, sz = (float(c) for c in part["size"])
    return to_unreal(part["center"]), (sy, sx, sz)


def part_yaw(part: dict) -> float:
    """Unreal yaw in degrees. Swapping x and y mirrors the frame, so the turn changes sign."""
    return -float(part.get("yaw_deg", 0.0))


def actor_label(part: dict) -> str:
    return part["name"] + ("_estimated" if part.get("estimated") else "")


def frame_rate(fps: float) -> tuple:
    """(numerator, denominator): NTSC rates such as 23.976 become 24000/1001."""
    whole = round(fps * 1.001)
    if abs(fps - whole / 1.001) < 0.005 and abs(fps - round(fps)) > 0.005:
        return whole * 1000, 1001
    return round(fps), 1
