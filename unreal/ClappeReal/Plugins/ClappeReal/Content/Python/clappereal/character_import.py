"""Sequence 2 stage 2: a mannequin sized to the measured performer, with Sequence 3's body animation and a face-only pass.

Steps, each started from the previous one's callback or tick:
  size the mesh -> Sequence 3 ingest + body solve, exported onto the sized mesh -> export again onto the plain mannequin
  -> face-only solve on a copy of the performance -> face export onto the gray head -> checks -> level.
The head is the MetaHuman face mesh attached to the body: its post-process AnimBP copies the body's pose
(CopyPoseFromMesh, attached parent), so it follows the body when the world ticks (Play, Simulate, a render).
"""
import json
import os
import time
from datetime import datetime

import unreal

from clappereal import character_math, naming, pipeline, stats

BODY = "/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body"
HEAD = "/MetaHumanBodyTracker/SMPLFN/Face/SKM_UEFN_Head_FaceMesh"
HEADLESS = "/MetaHumanBodyTracker/SMPLFN/MI_UEFN_Headless"
FEET = ("ball_l", "ball_r")


# --- the sized mesh (docs/api-notes.md, "Sequence 2 bone sizing") ---
def _pick(result):
    """Geometry Script calls return (DynamicMesh, value) tuples in Python: the value."""
    if isinstance(result, tuple):
        for x in result:
            if not isinstance(x, (unreal.DynamicMesh, bool)):
                return x
    return result


def _stretch(v, axes):
    for axis, s in axes:
        v = v + axis * (v.dot(axis) * (s - 1.0))
    return v


def size_mesh(src: str, dst: str, scales: dict):
    """Copy src to dst with each named bone's offset from its parent scaled, the skin moved with it, and the
    pelvis raised so the feet stay on the floor. Twist bones take their segment's factor."""
    if unreal.EditorAssetLibrary.does_asset_exist(dst):
        unreal.EditorAssetLibrary.delete_asset(dst)
    unreal.EditorAssetLibrary.duplicate_asset(src, dst)
    mesh = unreal.load_asset(dst)
    if not scales:  # the plain copy must reach the disk too, or a reopened level has no body
        unreal.EditorAssetLibrary.save_asset(dst, only_if_is_dirty=False)
        return mesh
    BW, Q = unreal.GeometryScript_BoneWeights, unreal.GeometryScript_MeshQueries
    dm = unreal.DynamicMesh()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        mesh, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    infos = list(_pick(BW.get_all_bones_info(dm)))
    names = [str(b.name) for b in infos]
    index = {n: i for i, n in enumerate(names)}
    scales = dict(scales)
    for i, b in enumerate(infos):  # a twist bone follows the scaled sibling that ends its segment
        if "twist" in names[i] and names[i] not in scales and b.parent_index >= 0:
            ends = [names[j] for j, c in enumerate(infos)
                    if c.parent_index == b.parent_index and "twist" not in names[j] and names[j] in scales]
            if ends:
                scales[names[i]] = scales[ends[0]]

    old_g = [b.world_transform for b in infos]

    def compose(local):
        out = []
        for i, b in enumerate(infos):
            out.append(local[i] if b.parent_index < 0 else
                       unreal.MathLibrary.compose_transforms(local[i], out[b.parent_index]))
        return out

    axes, new_l = {}, []
    for i, b in enumerate(infos):
        t = b.local_transform
        s = scales.get(names[i])
        if s and b.parent_index >= 0 and t.translation.length() > 1e-3:
            axis = t.translation.normal()
            known = axes.setdefault(b.parent_index, [])
            if not any(abs(axis.dot(a)) > 0.95 for a, _ in known):
                known.append((axis, s))
            t = unreal.Transform(t.translation * s, t.rotation.rotator(), t.scale3d)
        new_l.append(t)
    new_g = compose(new_l)
    lift = sum(old_g[index[f]].translation.z - new_g[index[f]].translation.z for f in FEET) / len(FEET)
    pelvis = index["pelvis"]
    if abs(lift) > 1e-3:
        t = new_l[pelvis]
        new_l[pelvis] = unreal.Transform(t.translation + unreal.Vector(0, 0, lift), t.rotation.rotator(), t.scale3d)
        new_g = compose(new_l)

    twist_parent = {i: b.parent_index for i, b in enumerate(infos) if "twist" in names[i]}
    positions = _pick(Q.get_all_vertex_positions(dm, False)).convert_vector_list_to_array()
    for vid, v in enumerate(positions):
        moved = unreal.Vector(0, 0, 0)
        for w in _pick(BW.get_vertex_bone_weights(dm, vid)):
            f = twist_parent.get(w.bone_index, w.bone_index)  # twist skin stretches with its segment
            local = old_g[f].inverse_transform_location(v)
            moved += new_g[f].transform_location(_stretch(local, axes.get(f, []))) * w.weight
        unreal.GeometryScript_MeshEdits.set_vertex_position(dm, vid, moved)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(
        dm, mesh, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD())

    modifier = unreal.SkeletonModifier()
    modifier.set_skeletal_mesh(mesh)
    for name, s in scales.items():
        t = modifier.get_bone_transform(name, False)
        t.translation = t.translation * s
        modifier.set_bone_transform(name, t, True)
    if abs(lift) > 1e-3:
        t = modifier.get_bone_transform("pelvis", False)
        t.translation = t.translation + unreal.Vector(0, 0, lift)
        modifier.set_bone_transform("pelvis", t, True)
    modifier.commit_skeleton_to_skeletal_mesh()
    unreal.EditorAssetLibrary.save_asset(dst, only_if_is_dirty=False)
    return mesh


# --- animation helpers ---
def _export(performance, path: str, target, face: bool):
    folder, name = os.path.split(path)
    options = unreal.MetaHumanPerformanceAnimationExportOptions()
    options.set_editor_property("asset_path", folder)
    options.set_editor_property("asset_name", name)
    options.set_editor_property("export_face", face)
    options.set_editor_property("export_body", not face)
    options.set_editor_property("target_skeleton_or_skeletal_mesh", target)
    mha = unreal.get_editor_subsystem(unreal.MetaHumanAnimatorScriptingSubsystem)
    exported = mha.export_performance_animation_sequence(performance, options)
    error = exported.get_editor_property("error_code").name
    if face and error == "NO_PROCESSED_FRAMES":  # the face was never seen: no animation, the head stays still
        return None
    if error != "NONE":
        raise RuntimeError(f"Exporting {name} failed: {error} {exported.get_editor_property('error_message')}")
    return exported.get_editor_property("animation_sequence")


def face_frames(animation, fps: float) -> int:
    """Frames on which the face solve left values: any CTRL_expressions_* curve has a key there."""
    lib = unreal.AnimationLibrary
    frames = set()
    for name in lib.get_animation_curve_names(animation, unreal.RawCurveTrackTypes.RCT_FLOAT):
        if str(name).startswith("CTRL_expressions"):
            times, _ = lib.get_float_keys(animation, name)
            frames.update(round(t * fps) for t in times)
    return len(frames)


def _feet(animation) -> dict:
    """Per foot: lists of z and (x, y) in cm, one per frame, in component space."""
    pose = unreal.AnimPoseExtensions
    options = unreal.AnimPoseEvaluationOptions()
    out = {f: {"z": [], "xy": []} for f in FEET}
    for frame in range(unreal.AnimationLibrary.get_num_frames(animation)):
        p = pose.get_anim_pose_at_frame(animation, frame, options)
        for f in FEET:
            t = pose.get_bone_pose(p, f, unreal.AnimPoseSpaces.WORLD).translation
            out[f]["z"].append(t.z)
            out[f]["xy"].append((t.x, t.y))
    return out


def contact(mannequin_anim, sized_anim, fps: float) -> dict:
    plain, sized = _feet(mannequin_anim), _feet(sized_anim)
    n = min(len(plain[FEET[0]]["z"]), len(sized[FEET[0]]["z"]))
    per_foot = {}
    for foot, other in (FEET, FEET[::-1]):
        mask = character_math.planted(plain[foot]["z"][:n], plain[foot]["xy"][:n], plain[other]["z"][:n], fps)
        per_foot[foot] = character_math.contact_check(plain[foot]["z"][:n], sized[foot]["z"][:n], mask)
    return {"ok": all(c["ok"] for c in per_foot.values()), **per_foot}


# --- the level ---
def _spawn(cls, location, rotation=(0.0, 0.0, 0.0), label=None):  # rotation: (roll, pitch, yaw)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(*location), unreal.Rotator(*rotation))
    if label:
        actor.set_actor_label(label)
    return actor


def summary_text(character: dict) -> str:
    used = [f"{name} {seg['length_m'] * 100:.0f} cm" for name, seg in character["segments"].items() if seg["used"]]
    head = f"Height {character['height_m']:.2f} m" if character.get("sized") else "Mannequin proportions"
    return " · ".join([head] + used)


def build_level(names, video: str, sized_mesh, body_anim, face_anim, fps: float, text: str, scale: float) -> str:
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.new_level(names.level):
        raise RuntimeError(f"Could not create level: {names.level}")
    _spawn(unreal.DirectionalLight, (0, 0, 500), (0, -45, 30), "Sun")
    _spawn(unreal.SkyLight, (0, 0, 400), label="Sky_Light")
    _spawn(unreal.SkyAtmosphere, (0, 0, 0), label="Atmosphere")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor = actors.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"), unreal.Vector(0, 0, 0))
    floor.set_actor_label("Floor")
    floor.set_actor_scale3d(unreal.Vector(20, 20, 1))

    body, head = spawn_character(sized_mesh, scale)

    _spawn(unreal.CameraActor, (130, 650, 140), (0, -5, -90), "Comparison_Camera")
    label = _spawn(unreal.TextRenderActor, (-120, 0, 215), (0, 0, 90), "Measurements")
    label.text_render.set_text(text)
    label.text_render.set_editor_property("world_size", 9.0)
    label.text_render.set_editor_property("horizontal_alignment", unreal.HorizTextAligment.EHTA_CENTER)

    plate = _spawn(unreal.MediaPlate, (300, 0, 110), (0, 0, -90), "Source_Video")
    plate.set_actor_scale3d(unreal.Vector(3, 3, 3))
    media = plate.media_plate_component
    media.set_editor_property("loop", True)
    media.set_editor_property("auto_play", True)
    media.set_enable_audio(False)
    media.select_external_media(video)
    media.open()
    media.play()

    folder, name = os.path.split(names.sequence)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    frames = unreal.AnimationLibrary.get_num_frames(body_anim)
    seq.set_display_rate(unreal.FrameRate(*_rate(fps)))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    add_animation_tracks(seq, body, head, body_anim, face_anim, frames)
    add_player(seq)
    levels.save_current_level()
    return seq.get_path_name()


def spawn_character(sized_mesh, scale: float):
    """The sized gray body and the face mesh attached to it, at the origin."""
    body = _spawn(unreal.SkeletalMeshActor, (0, 0, 0), label="ClappeReal_Character")
    body.skeletal_mesh_component.set_skeletal_mesh_asset(sized_mesh)
    body.skeletal_mesh_component.set_material(0, unreal.load_asset(HEADLESS))
    body.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    head = _spawn(unreal.SkeletalMeshActor, (0, 0, 0), label="ClappeReal_Head")
    head.skeletal_mesh_component.set_skeletal_mesh_asset(unreal.load_asset(HEAD))
    keep = unreal.AttachmentRule.KEEP_RELATIVE
    head.attach_to_component(body.skeletal_mesh_component, "", keep, keep, keep, False)
    return body, head


def add_animation_tracks(seq, body, head, body_anim, face_anim, frames: int, body_keys=None, yaw: float = 0.0) -> None:
    """body_keys: (frame, x, y, z) locations in cm that move the body along the performer's track, turned by yaw."""
    for actor, animation in ((body, body_anim), (head, face_anim)):
        if animation is None:
            continue
        binding = seq.add_possessable(actor)
        track = binding.add_track(unreal.MovieSceneSkeletalAnimationTrack)
        section = track.add_section()
        section.set_range(0, frames)
        params = section.get_editor_property("params")
        params.set_editor_property("animation", animation)
        section.set_editor_property("params", params)
        if actor is body and body_keys:
            moves = binding.add_track(unreal.MovieScene3DTransformTrack).add_section()
            moves.set_range(0, frames)
            channels = moves.get_all_channels()  # location x y z, rotation roll pitch yaw, scale x y z
            for frame, x, y, z in body_keys:
                at = unreal.FrameNumber(int(frame))
                for ch, value in zip(channels[:6], (x, y, z, 0.0, 0.0, yaw)):
                    ch.add_key(at, value)
    unreal.EditorAssetLibrary.save_asset(seq.get_path_name(), only_if_is_dirty=False)


def add_player(seq) -> None:
    player = _spawn(unreal.LevelSequenceActor, (0, 0, 0), label="Sequence_Player")  # plays on Play / Simulate
    player.set_sequence(seq)
    settings = player.get_editor_property("playback_settings")
    settings.set_editor_property("auto_play", True)
    loop = settings.get_editor_property("loop_count")
    loop.set_editor_property("value", -1)
    settings.set_editor_property("loop_count", loop)
    player.set_editor_property("playback_settings", settings)


def _rate(fps: float) -> tuple:
    for num, den in ((24000, 1001), (30000, 1001), (60000, 1001)):
        if abs(fps - num / den) < 0.01:
            return num, den
    return int(round(fps)), 1


# --- the run ---
class CharacterBuild:
    def __init__(self, request: dict, quit_when_done: bool):
        self.request = request
        self.quit_when_done = quit_when_done
        self.start_time = time.monotonic()
        self.lap_time = self.start_time
        self.timings = {}
        self.warnings = []
        self.result = {"kind": "character", "video": request.get("video"), "ok": False, "error": "", "warnings": []}
        self.handle = None
        self.face_error = None

    def lap(self, name: str):
        now = time.monotonic()
        self.timings[name] = round(now - self.lap_time, 1)
        self.lap_time = now

    def start(self):
        with open(self.request["result"], encoding="utf-8") as fh:
            self.stage1 = json.load(fh)
        if not self.stage1.get("ok"):
            raise RuntimeError(self.stage1.get("error") or "stage 1 failed")
        with open(self.request["character"], encoding="utf-8") as fh:
            self.character = json.load(fh)
        self.video = naming.validate_video(self.request["video"])
        when = naming.run_time(self.request["time"]) if self.request.get("time") else datetime.now()
        self.names = naming.character_run_names(self.video, when)
        self.result["take"] = self.names.take

        scales = character_math.bone_scales(self.character, character_math.MANNEQUIN_M)
        self.scale = 1.0
        try:
            self.sized_mesh = size_mesh(BODY, self.names.sized_mesh, scales)
        except Exception as exc:  # the route failed: plain copy, scaled as a whole to the measured height
            unreal.log_warning(f"ClappeReal: sizing the bones failed ({exc}); scaling the mannequin uniformly")
            self.sized_mesh = size_mesh(BODY, self.names.sized_mesh, {})
            if self.character.get("sized"):
                self.scale = self.character["height_m"] / character_math.MANNEQUIN_HEIGHT_M
            self.warnings.append(f"bone sizing failed, uniform scale {self.scale:.3f} used: {exc}")
        self.result["sized_mesh"] = self.sized_mesh.get_path_name()
        self.lap("size")

        n = self.names
        runner_names = naming.RunNames(take=n.take, capture_data=n.capture_data, performance=n.performance,
                                       animation=n.body_animation, sequence=n.sequence, level=n.level,
                                       folder=n.folder)
        pipeline.run(self.video, self.result["sized_mesh"], False, runner_names, self._after_body)

    def _after_body(self, body: dict):
        try:
            if not body.get("ok"):
                raise RuntimeError(body.get("error") or "the body solve failed")
            self.body = body
            self.warnings += body.get("warnings", [])
            for key, value in body.get("timings_s", {}).items():
                self.timings[key] = value
            self.lap_time = time.monotonic()
            self.fps = body["clip"]["fps"]
            performance = unreal.load_asset(body["performance"])
            self.body_anim = unreal.load_asset(body["animation"])
            self.mannequin_anim = _export(performance, self.names.mannequin_animation, unreal.load_asset(BODY), False)
            self.lap("mannequin_export")

        except Exception as exc:
            self._finish(False, str(exc))
            return
        try:
            unreal.EditorAssetLibrary.duplicate_asset(body["performance"], self.names.face_performance)
            self.face_perf = unreal.load_asset(self.names.face_performance)
            self.face_perf.set_editor_property("face_tracking", True)
            self.face_perf.set_editor_property("body_tracking", False)
            unreal.log("ClappeReal: face solve started")
            self.face_perf.start_pipeline(True)
            self.handle = unreal.register_slate_post_tick_callback(self._wait_for_face)
        except Exception as exc:  # no face: the run still finishes with the body
            self.face_error = exc
            try:
                self._after_face()
            except Exception as exc2:
                self._finish(False, str(exc2))

    def _wait_for_face(self, _delta):
        if self.face_perf.is_processing():
            return
        unreal.unregister_slate_post_tick_callback(self.handle)
        self.handle = None
        try:
            self._after_face()
        except Exception as exc:
            self._finish(False, str(exc))

    def _face_animation(self):
        if self.face_error is not None:
            raise self.face_error
        unreal.EditorAssetLibrary.save_asset(self.names.face_performance, only_if_is_dirty=False)
        return _export(self.face_perf, self.names.face_animation, unreal.load_asset(HEAD), True)

    def _after_face(self):
        self.lap("face_solve")
        face_anim, failed_face = character_math.try_face(self._face_animation)
        with_values = face_frames(face_anim, self.fps) if face_anim else 0
        face = dict(character_math.face_check(with_values, self.body["clip"]["frames"]),
                    frames_with_values=with_values, frame_count=self.body["clip"]["frames"])
        if failed_face:
            face.update(ok=False, reason=failed_face)
        if not face["ok"]:
            self.warnings.append(face["reason"])
            face_anim = None
        self.lap("face_export")

        failed = set(self.character.get("warnings", []))
        unused = [name for name, seg in self.character["segments"].items() if not seg["used"]]
        checks = {
            "trust": {"ok": "trust" not in failed, "unused": unused},
            "height": {"ok": "height" not in failed, "height_m": self.character["height_m"]},
            "symmetry": {"ok": "symmetry" not in failed},
            "contact": contact(self.mannequin_anim, self.body_anim, self.fps),
            "face": face,
        }
        if not checks["contact"]["ok"]:
            self.warnings.append("a sized foot sits farther from the floor than the mannequin's")
        self.lap("checks")

        text = summary_text(self.character)
        self.result["sequence"] = self._build(face_anim, text)
        self.lap("scene")
        self.result.update(level=self.names.level, checks=checks, measurements=text, animations={
            "body": self.body_anim.get_path_name(), "mannequin": self.mannequin_anim.get_path_name(),
            "face": face_anim.get_path_name() if face_anim else None})
        self._done()

    def _build(self, face_anim, text: str) -> str:
        """The level with the character in it; returns the level sequence path. CombinedBuild overrides this."""
        return build_level(self.names, self.video, self.sized_mesh, self.body_anim, face_anim, self.fps, text,
                           self.scale)

    def _done(self):
        self._finish(True, "")

    def _finish(self, ok: bool, error: str):
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)
            self.handle = None
        stage1 = {"measure": self.stage1.get("total_s", 0.0)} if hasattr(self, "stage1") else {}
        timings = dict(stage1, **self.timings)
        self.result.update(ok=ok, error=error, warnings=self.warnings, timings_s=timings,
                           total_s=round(sum(timings.values()), 1),
                           machine=stats.machine_info(unreal.SystemLibrary.get_engine_version()),
                           finished_at=datetime.now().isoformat(timespec="seconds"))
        pipeline._report(self.result, self.quit_when_done)


_active = []  # keeps each build alive while its callbacks run


def run_request(request: dict, quit_when_done: bool):
    """request: video, character (character.json path), result (stage 1 result.json), optional time."""
    build = CharacterBuild(request, quit_when_done)
    _active.append(build)
    try:
        build.start()
    except Exception as exc:
        build._finish(False, str(exc))
    return build
