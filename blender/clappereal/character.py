"""The gray mannequin: an armature built in code in a T-pose facing +y (left arm along -x, soles at z 0), gray capsules
on its bones, sized like the Unity package's CharacterBuilder and keyed from motion.json's world deltas."""
import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

from . import build_scene, files

NAME = "Character"
FOOT_HEIGHT = 0.08
TOE_LENGTH = 0.12
NO_PERFORMER_WARNING = "scene.json has no performer position: the character stands 3 m in front of the camera"

MANNEQUIN = {  # metres, the same table as stage 1's MANNEQUIN_M
    "thigh": 0.3905, "shin": 0.4256, "upper_arm": 0.2665, "forearm": 0.2235,
    "spine": 0.4408, "neck_head": 0.1787, "shoulder_width": 0.3556, "hip_width": 0.1550,
}

PARENT = {
    "Hips": None, "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck",
    "LeftShoulder": "Chest", "LeftUpperArm": "LeftShoulder", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightShoulder": "Chest", "RightUpperArm": "RightShoulder", "RightLowerArm": "RightUpperArm",
    "RightHand": "RightLowerArm",
    "LeftUpperLeg": "Hips", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg", "LeftToes": "LeftFoot",
    "RightUpperLeg": "Hips", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg", "RightToes": "RightFoot",
}


def _measured(c, segment) -> float | None:
    s = ((c or {}).get("segments") or {}).get(segment) or {}
    length = s.get("length_m")
    return length if s.get("used") and length and length > 0 else None


def lengths(c: dict | None, hip_height: float | None) -> dict:
    """Measured segments from character.json. With a motion, the others follow the body the motion was made with
    (scaled by hip_height over the mannequin's hip height; with only one of thigh and shin measured, the other fills
    the leg). Without a motion they keep the mannequin's length."""
    l = {k: (_measured(c, k) or v) for k, v in MANNEQUIN.items()}
    if hip_height is None or hip_height <= FOOT_HEIGHT + 0.2:
        return l
    legs = hip_height - FOOT_HEIGHT
    k = legs / (MANNEQUIN["thigh"] + MANNEQUIN["shin"])
    for seg in MANNEQUIN:
        if _measured(c, seg) is None:
            l[seg] = MANNEQUIN[seg] * k
    thigh, shin = _measured(c, "thigh") is not None, _measured(c, "shin") is not None
    if thigh != shin:
        free, fixed = ("shin", "thigh") if thigh else ("thigh", "shin")
        if legs - l[fixed] > 0.1:
            l[free] = legs - l[fixed]
    return l


def joints(l: dict) -> dict:
    """Each bone's head and tail in the T-pose (Unity's layout with its y and z swapped)."""
    hip_z = FOOT_HEIGHT + l["shin"] + l["thigh"]
    spine, half_w, half_hip = l["spine"], l["shoulder_width"] / 2, l["hip_width"] / 2
    shoulder_z = hip_z + 0.92 * spine
    head = {
        "Hips": (0, 0, hip_z), "Spine": (0, 0, hip_z + 0.2 * spine), "Chest": (0, 0, hip_z + 0.55 * spine),
        "Neck": (0, 0, hip_z + spine), "Head": (0, 0, hip_z + spine + 0.4 * l["neck_head"]),
    }
    tail = {"Head": (0, 0, hip_z + spine + l["neck_head"] + 0.1)}
    for side, p in ((-1, "Left"), (1, "Right")):
        head[p + "Shoulder"] = (side * 0.03, 0, shoulder_z)
        head[p + "UpperArm"] = (side * half_w, 0, shoulder_z)
        head[p + "LowerArm"] = (side * (half_w + l["upper_arm"]), 0, shoulder_z)
        head[p + "Hand"] = (side * (half_w + l["upper_arm"] + l["forearm"]), 0, shoulder_z)
        tail[p + "Hand"] = (side * (half_w + l["upper_arm"] + l["forearm"] + 0.18), 0, shoulder_z)
        head[p + "UpperLeg"] = (side * half_hip, 0, hip_z)
        head[p + "LowerLeg"] = (side * half_hip, 0, FOOT_HEIGHT + l["shin"])
        head[p + "Foot"] = (side * half_hip, 0, FOOT_HEIGHT)
        head[p + "Toes"] = (side * half_hip, TOE_LENGTH, 0.02)
        tail[p + "Toes"] = (side * half_hip, TOE_LENGTH + 0.05, 0.02)
    tail["Hips"] = head["Spine"]
    for name, parent in PARENT.items():
        if parent and parent not in tail and parent != "Chest":
            tail[parent] = head[name]
    tail["Chest"] = head["Neck"]
    return {n: (Vector(head[n]), Vector(tail[n])) for n in PARENT}


def _capsule_mesh(name: str, radius: float, length: float):
    """A capsule along local +Z, centred on the origin."""
    bm = bmesh.new()
    half = max(length / 2 - radius, 0.0)
    segs, rings = 12, 4
    for i in range(rings * 2 + 2):
        top = i > rings
        k = (i - rings - 1) if top else i
        a = (math.pi / 2) * (k / rings) if top else -math.pi / 2 + (math.pi / 2) * (k / rings)
        z = radius * math.sin(a) + (half if top else -half)
        r = radius * math.cos(a)
        for j in range(segs):
            t = 2 * math.pi * j / segs
            bm.verts.new((r * math.cos(t), r * math.sin(t), z))
    bm.verts.ensure_lookup_table()
    n_rows = rings * 2 + 2
    for i in range(n_rows - 1):
        for j in range(segs):
            a, b = i * segs + j, i * segs + (j + 1) % segs
            bm.faces.new((bm.verts[a], bm.verts[b], bm.verts[b + segs], bm.verts[a + segs]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    mesh.shade_smooth()
    bm.free()
    return mesh


def _capsules(scene, arm, j: dict, l: dict, material):
    def put(bone, a, b, radius):
        a, b = Vector(a), Vector(b)
        mesh = _capsule_mesh(bone + "_mesh", radius, max((b - a).length, 2 * radius))
        mesh.materials.append(material)
        obj = bpy.data.objects.new(bone + "_mesh", mesh)
        scene.collection.objects.link(obj)
        world = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(b - a).to_matrix().to_4x4()
        rest = arm.data.bones[bone]
        bone_frame = arm.matrix_world @ rest.matrix_local @ Matrix.Translation((0, rest.length, 0))
        obj.parent, obj.parent_type, obj.parent_bone = arm, "BONE", bone
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = bone_frame.inverted() @ world

    h = {n: hd for n, (hd, _) in j.items()}
    put("Hips", h["LeftUpperLeg"], h["RightUpperLeg"], 0.11)
    put("Spine", h["Spine"], h["Chest"], 0.12)
    put("Chest", h["Chest"], h["Neck"], 0.14)
    put("Neck", h["Neck"], h["Head"], 0.05)
    put("Head", h["Head"], h["Head"] + Vector((0, 0, 0.6 * l["neck_head"] + 0.1)), 0.1)
    for side, p in ((-1, "Left"), (1, "Right")):
        put(p + "Shoulder", h[p + "Shoulder"], h[p + "UpperArm"], 0.05)
        put(p + "UpperArm", h[p + "UpperArm"], h[p + "LowerArm"], 0.05)
        put(p + "LowerArm", h[p + "LowerArm"], h[p + "Hand"], 0.04)
        put(p + "Hand", h[p + "Hand"], h[p + "Hand"] + Vector((side * 0.18, 0, 0)), 0.04)
        put(p + "UpperLeg", h[p + "UpperLeg"], h[p + "LowerLeg"], 0.07)
        put(p + "LowerLeg", h[p + "LowerLeg"], h[p + "Foot"], 0.055)
        foot = h[p + "Foot"]
        put(p + "Foot", (foot.x, -0.05, 0.04), (foot.x, TOE_LENGTH, 0.04), 0.045)


def _place(arm, s: dict, warnings: list):
    """Without a motion: at the performer, facing their way; else 3 m in front of the first camera key."""
    p = s.get("performer") or {}
    if p.get("position"):
        f = Vector(p.get("facing") or (0, -1, 0))
        f.z = 0
        arm.location = p["position"]
        arm.rotation_euler = (0, 0, math.atan2(-f.x, f.y) if f.length > 1e-3 else 0)
        return
    warnings.append(NO_PERFORMER_WARNING)
    keys = (s.get("camera") or {}).get("frames") or []
    if not keys:
        return
    forward = Vector(keys[0]["forward"])
    forward.z = 0
    forward = forward.normalized() if forward.length > 1e-3 else Vector((0, 1, 0))
    at = Vector(keys[0]["position"]) + 3 * forward
    at.z = 0
    arm.location = at
    arm.rotation_euler = (0, 0, math.atan2(forward.x, -forward.y))  # facing back toward the camera


def _depth(name: str) -> int:
    d = 0
    while PARENT[name]:
        name, d = PARENT[name], d + 1
    return d


def _key_motion(scene, arm, motion: dict, start: int):
    bones = motion["bones"]
    rest = {n: arm.data.bones[n].matrix_local.to_quaternion() for n in bones}
    hips_head = arm.data.bones["Hips"].head_local.copy()
    order = sorted(bones, key=_depth)
    previous = {}
    restore = build_scene.linear_keys()
    try:
        for f in motion["frames"]:
            delta = {n: Quaternion(q) for n, q in zip(bones, f["rotations"])}
            frame = build_scene.blender_frame(f["frame"], start)
            for n in order:
                parent = PARENT[n]
                dp = delta[parent] if parent else Quaternion()
                q = rest[n].inverted() @ dp.inverted() @ delta[n] @ rest[n]
                if n in previous and q.dot(previous[n]) < 0:
                    q = -q
                previous[n] = q
                pb = arm.pose.bones[n]
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=frame)
            hips = arm.pose.bones["Hips"]
            hips.location = rest["Hips"].inverted() @ (Vector(f["root"]) - hips_head)
            hips.keyframe_insert("location", frame=frame)
    finally:
        restore()


def build_character(scene, character: dict | None, s: dict, motion: dict | None, material, warnings: list):
    """The armature named Character, with its capsules; keyed from the motion, or placed at the performer."""
    l = lengths(character, (motion or {}).get("hip_height_m"))
    j = joints(l)
    data = bpy.data.armatures.new(NAME)
    arm = bpy.data.objects.new(NAME, data)
    scene.collection.objects.link(arm)
    view_layer = scene.view_layers[0]
    previous_active = view_layer.objects.active
    view_layer.objects.active = arm
    with bpy.context.temp_override(scene=scene, view_layer=view_layer, active_object=arm, object=arm):
        bpy.ops.object.mode_set(mode="EDIT")
        for n in files.BONES:
            eb = data.edit_bones.new(n)
            eb.head, eb.tail = j[n]
            eb.roll = 0.0
            if PARENT[n]:
                eb.parent = data.edit_bones[PARENT[n]]
        bpy.ops.object.mode_set(mode="OBJECT")
    view_layer.objects.active = previous_active
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    _capsules(scene, arm, j, l, material)
    if motion:
        _key_motion(scene, arm, motion, s["clip"]["shot"][0])
    else:
        _place(arm, s, warnings)
    return arm
