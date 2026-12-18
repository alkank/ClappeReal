"""Builds the scene from stage 1's files: a new Blender scene with the room, Film_Camera and the character.
Scene axes are Blender's (x right, y forward, z up, metres), so positions copy straight through."""
import math
import os
from dataclasses import dataclass, field
from datetime import datetime

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import files

CAMERA_NAME = "Film_Camera"
GRAY = "ClappeReal_Gray"
NO_MOTION_WARNING = "motion.json is missing: the character stands in its T-pose"


@dataclass
class BuildResult:
    scene: "bpy.types.Scene"
    warnings: list = field(default_factory=list)
    cover_frame: int = 0


def camera_rotation(forward, up) -> Quaternion:
    """A Blender camera looking along `forward` with `up` up: it looks down its local -Z, local +Y is up."""
    f = Vector(forward).normalized()
    r = f.cross(Vector(up)).normalized()
    u = r.cross(f).normalized()
    return Matrix((r, u, -f)).transposed().to_quaternion()


def camera_at(keys: list, frame: float):
    """Position and focal lerped, rotation slerped between the neighbouring camera keys, held outside them."""
    k = sorted(keys, key=lambda x: x["frame"])
    i = 0
    while i < len(k) - 2 and frame > k[i + 1]["frame"]:
        i += 1
    a, b = k[i], k[min(i + 1, len(k) - 1)]
    t = 0.0 if b["frame"] == a["frame"] else min(1.0, max(0.0, (frame - a["frame"]) / (b["frame"] - a["frame"])))
    p = Vector(a["position"]).lerp(Vector(b["position"]), t)
    q = camera_rotation(a["forward"], a["up"]).slerp(camera_rotation(b["forward"], b["up"]), t)
    return p, q, a["focal_mm"] + (b["focal_mm"] - a["focal_mm"]) * t


def gray_material(shade: float = 0.5):
    mat = bpy.data.materials.get(GRAY)
    if mat is None:
        mat = bpy.data.materials.new(GRAY)
        mat.diffuse_color = (shade, shade, shade, 1.0)
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (shade, shade, shade, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.8
    return mat


def _box_mesh(name: str, size) -> "bpy.types.Mesh":
    """A box of `size` metres centred on its origin, its own mesh: editing one part moves no other."""
    hx, hy, hz = (float(v) / 2 for v in size)
    v = [(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], faces)
    mesh.update()
    mesh.materials.append(gray_material())
    return mesh


def _new_scene(name: str):
    base = f"{name}_{datetime.now():%Y%m%d_%H%M%S}"
    unique, n = base, 2
    while unique in bpy.data.scenes:
        unique, n = f"{base}_{n}", n + 1
    scene = bpy.data.scenes.new(unique)
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    return scene


def blender_frame(clip_frame: int, shot_start: int) -> int:
    """Blender frame 1 is the shot's first clip frame."""
    return clip_frame - shot_start + 1


def _set_timing(scene, clip: dict):
    fps = float(clip["fps"])
    scene.render.fps = max(1, round(fps))
    scene.render.fps_base = scene.render.fps / fps
    shot = clip["shot"]
    scene["clappereal_shot_start"] = int(shot[0])
    scene.frame_start, scene.frame_end = 1, blender_frame(shot[1], shot[0])
    if clip.get("size") and len(clip["size"]) == 2:
        scene.render.resolution_y, scene.render.resolution_x = int(clip["size"][0]), int(clip["size"][1])
        scene.render.resolution_percentage = 100


def _room(scene, s: dict):
    room = bpy.data.collections.new("Room")
    scene.collection.children.link(room)
    for p in s.get("parts", []):
        name = p.get("name") or p.get("kind") or "part"
        obj = bpy.data.objects.new(name, _box_mesh(name, p["size"]))
        obj.location = p["center"]
        obj.rotation_euler = (0.0, 0.0, math.radians(p.get("yaw_deg") or 0.0))
        room.objects.link(obj)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.rotation_euler = (math.radians(45), 0.0, math.radians(30))
    scene.collection.objects.link(sun)


def linear_keys():
    """New keyframes interpolate linearly while building; call the returned function to restore the preference."""
    edit = bpy.context.preferences.edit
    before = edit.keyframe_new_interpolation_type
    edit.keyframe_new_interpolation_type = "LINEAR"
    return lambda: setattr(edit, "keyframe_new_interpolation_type", before)


def _camera(scene, s: dict, motion: dict | None):
    cam_data = bpy.data.cameras.new(CAMERA_NAME)
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = float(s["camera"].get("sensor_height_mm", 24.0))
    cam_data.sensor_width = float(s["camera"].get("sensor_width_mm", 36.0))
    cam_data.clip_start = 0.05
    cam = bpy.data.objects.new(CAMERA_NAME, cam_data)
    cam.rotation_mode = "QUATERNION"
    scene.collection.objects.link(cam)
    scene.camera = cam

    keys, start = s["camera"]["frames"], s["clip"]["shot"][0]
    if motion and any(f.get("floor_offset") is not None for f in motion["frames"]):
        samples = [(f["frame"], f.get("floor_offset") or 0.0) for f in sorted(motion["frames"], key=lambda f: f["frame"])]
    else:  # Unity's rule: the camera keys, or every motion frame lowered by floor_offset
        samples = [(k["frame"], 0.0) for k in sorted(keys, key=lambda k: k["frame"])]
    restore = linear_keys()
    try:
        previous = None
        for frame, drop in samples:
            p, q, focal = camera_at(keys, frame)
            p.z -= drop
            if previous is not None and q.dot(previous) < 0:
                q = -q
            previous = q
            f = blender_frame(frame, start)
            cam.location, cam.rotation_quaternion, cam_data.lens = p, q, focal
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_quaternion", frame=f)
            cam_data.keyframe_insert("lens", frame=f)
    finally:
        restore()
    return cam


def build(out_dir: str, name: str) -> BuildResult:
    """A new scene from stage 1's folder; the user's scenes are left as they are."""
    s = files.load_scene(os.path.join(out_dir, "scene.json"))
    motion = files.load_motion(os.path.join(out_dir, "motion.json"))
    scene = _new_scene(name)
    result = BuildResult(scene=scene, cover_frame=int((s.get("performer") or {}).get("frame") or s["clip"]["shot"][0]))
    if motion is None:
        result.warnings.append(NO_MOTION_WARNING)
    _set_timing(scene, s["clip"])
    _room(scene, s)
    _camera(scene, s, motion)
    from . import character
    person = files.load_character(os.path.join(out_dir, "character", "character.json"))
    character.build_character(scene, person, s, motion, gray_material(), result.warnings)
    scene.frame_set(scene.frame_start)
    return result
