"""A synthetic room seen from a camera at the origin, in OpenCV camera axes (x right, y down, z forward)."""
import numpy as np

FLOOR_Y = 1.13  # camera height above the floor
BENCH_Y = 0.68  # bench top, 0.45 m above the floor
WALL_Z = 4.2
YAW_DEG = 10.0


def _grid(a, b, c, d, step=0.05):
    u, v = np.meshgrid(np.arange(a, b, step), np.arange(c, d, step))
    return u.ravel(), v.ravel()


def room(yaw_deg: float = YAW_DEG, with_floor: bool = True):
    """(points, normals) of floor, a bench top and the back wall, the room turned by yaw about the vertical."""
    parts = []
    if with_floor:
        x, z = _grid(-2, 3, 1, WALL_Z)
        parts.append((np.c_[x, np.full_like(x, FLOOR_Y), z], [0, -1, 0]))
        x, z = _grid(0, 1, 2.5, 3)
        parts.append((np.c_[x, np.full_like(x, BENCH_Y), z], [0, -1, 0]))
    x, y = _grid(-2, 3, FLOOR_Y - 2.7, FLOOR_Y)
    parts.append((np.c_[x, y, np.full_like(x, WALL_Z)], [0, 0, -1]))
    pts = np.vstack([p for p, _ in parts])
    nrm = np.vstack([np.tile(n, (len(p), 1)) for p, n in parts]).astype(float)
    a = np.radians(yaw_deg)
    rot = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])  # about the camera's y axis
    return pts @ rot.T, nrm @ rot.T
