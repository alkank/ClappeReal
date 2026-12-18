"""Where the character goes in the combined level (no unreal import, so it runs in plain unit tests)."""
import math

from .scene_math import to_unreal, to_unreal_dir

FALLBACK_DISTANCE_M = 3.0


def _yaw(dx: float, dy: float) -> float:
    return math.degrees(math.atan2(dy, dx))


def _vec3(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def _valid_performer(p) -> bool:
    return (isinstance(p, dict) and isinstance(p.get("frame"), int) and not isinstance(p.get("frame"), bool)
            and _vec3(p.get("position")) and _vec3(p.get("facing")))


def target(scene: dict) -> tuple:
    """(position cm, facing yaw deg, frame, found) in Unreal axes: the performer, else 3 m in front of the first
    camera on the floor, facing it, at the camera's first frame (the shot's start). A malformed performer falls back."""
    performer = scene.get("performer")
    if _valid_performer(performer):
        f = to_unreal_dir(performer["facing"])
        return to_unreal(performer["position"]), _yaw(f[0], f[1]), int(performer["frame"]), True
    cam = scene["camera"]["frames"][0]
    fx, fy = cam["forward"][0], cam["forward"][1]
    length = math.hypot(fx, fy) or 1.0
    fx, fy = fx / length, fy / length
    x, y = cam["position"][0] + fx * FALLBACK_DISTANCE_M, cam["position"][1] + fy * FALLBACK_DISTANCE_M
    back = to_unreal_dir([-fx, -fy, 0.0])
    return to_unreal([x, y, 0.0]), _yaw(back[0], back[1]), int(cam["frame"]), False


def facing_yaw(right_minus_left: tuple) -> float:
    """Unreal yaw of forward = (right - left) x up: a body whose right side is +Y faces +X."""
    rx, ry, _ = right_minus_left
    return _yaw(ry, -rx)


def place_actor(target_xy: tuple, target_yaw: float, anim_feet_xy: tuple, anim_yaw: float) -> tuple:
    """Actor (x, y, yaw) that puts the animation's feet midpoint and facing (sampled with the actor at the origin,
    yaw 0) on the target."""
    yaw = (target_yaw - anim_yaw + 180.0) % 360.0 - 180.0
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ax, ay = anim_feet_xy
    return target_xy[0] - (ax * c - ay * s), target_xy[1] - (ax * s + ay * c), yaw


def _track(scene: dict) -> list:
    performer = scene.get("performer")
    points = performer.get("track") if _valid_performer(performer) else None
    if not isinstance(points, list) or len(points) < 2:
        return []
    if not all(isinstance(p, dict) and isinstance(p.get("frame"), int) and _vec3(p.get("position")) for p in points):
        return []
    return points


def track_frames(scene: dict) -> list:
    """Frames of the performer's floor track, when it has two points or more; else empty (one placement only)."""
    return [p["frame"] for p in _track(scene)]


def track_keys(scene: dict, yaw: float, anim_points: dict) -> list:
    """(frame, x, y, z) actor locations in cm that put the animation's shoulders midpoint (x, y, z sampled with the
    actor at the origin, yaw 0, keyed by frame) on the performer's track, with the actor turned by yaw: z lifts a
    performer who sits on a bench off the floor the body solve put them on."""
    keys = []
    for p in _track(scene):
        tx, ty, tz = to_unreal(p["position"])
        ax, ay, az = anim_points[p["frame"]]
        x, y, _ = place_actor((tx, ty), yaw, (ax, ay), 0.0)
        keys.append((p["frame"], x, y, tz - az))
    return keys


COVER_WIDTH = 1280


def cover_view(camera: dict, frame: int) -> tuple:
    """(horizontal field of view in degrees, width, height) of the cover image: the focal length of the camera
    frame nearest to the cover frame, on the scene's sensor."""
    nearest = min(camera["frames"], key=lambda f: abs(f["frame"] - frame))
    width_mm = float(camera["sensor_width_mm"])
    fov = math.degrees(2 * math.atan(width_mm / (2 * float(nearest["focal_mm"]))))
    return fov, COVER_WIDTH, round(COVER_WIDTH * float(camera["sensor_height_mm"]) / width_mm)
