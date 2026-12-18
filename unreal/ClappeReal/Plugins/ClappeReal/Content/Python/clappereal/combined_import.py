"""The combined level (scripts/run-scene.ps1): Sequence 1's blockout and Film_Camera, with Sequence 2's sized
character standing where the performer stands, and a cover screenshot through Film_Camera."""
import json
import os
import time
from datetime import datetime

import unreal

from . import character_import, combined_math, jobs, naming, scene_import

SETTLE_S = 1.0  # let the scrubbed pose reach the meshes before the capture
WARN_FALLBACK = "the performer's position was not found; the character is placed in front of the camera"
WARN_COVER = "the cover image could not be taken"


def _bone(pose, name: str):
    return unreal.AnimPoseExtensions.get_bone_pose(pose, name, unreal.AnimPoseSpaces.WORLD).translation


def animation_at(animation, frame: int, scale: float) -> tuple:
    """(feet midpoint xy in cm, facing yaw) of the animation at a frame, with the actor at the origin, yaw 0."""
    last = unreal.AnimationLibrary.get_num_frames(animation) - 1
    pose = unreal.AnimPoseExtensions.get_anim_pose_at_frame(animation, max(0, min(frame, last)),
                                                            unreal.AnimPoseEvaluationOptions())
    left, right = _bone(pose, "foot_l"), _bone(pose, "foot_r")
    hips = _bone(pose, "thigh_r") - _bone(pose, "thigh_l")
    feet = ((left.x + right.x) / 2 * scale, (left.y + right.y) / 2 * scale)
    return feet, combined_math.facing_yaw((hips.x, hips.y, hips.z))


def shoulders_at(animation, frame: int, scale: float) -> tuple:
    """Shoulders (upper arms) midpoint xyz in cm of the animation at a frame, with the actor at the origin, yaw 0:
    the joints stage 1's performer track follows."""
    last = unreal.AnimationLibrary.get_num_frames(animation) - 1
    pose = unreal.AnimPoseExtensions.get_anim_pose_at_frame(animation, max(0, min(frame, last)),
                                                            unreal.AnimPoseEvaluationOptions())
    left, right = _bone(pose, "upperarm_l"), _bone(pose, "upperarm_r")
    return (left.x + right.x) / 2 * scale, (left.y + right.y) / 2 * scale, (left.z + right.z) / 2 * scale


class CombinedBuild(character_import.CharacterBuild):
    def __init__(self, request: dict, quit_when_done: bool):
        with open(request["combined"], encoding="utf-8") as fh:
            stage1 = json.load(fh)
        request = jobs.combined_request(request, stage1)
        super().__init__(request, quit_when_done)
        self.result.update(kind="combined", video_note=request["video_note"])
        self.saved_dir = os.path.dirname(request["combined"])
        self.scene_path = stage1.get("scene")
        self.cover_handle = None

    def start(self):
        with open(self.request["combined"], encoding="utf-8") as fh:
            if not json.load(fh).get("ok"):
                raise RuntimeError("stage 1 failed")
        with open(self.scene_path, encoding="utf-8") as fh:
            self.scene = json.load(fh)
        when = naming.run_time(self.request["time"]) if self.request.get("time") else datetime.now()
        self.combined_names = naming.combined_run_names(self.request["video"], when)
        super().start()

    def _build(self, face_anim, text: str) -> str:
        levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        seq_path = scene_import.build(self.video, self.scene, self.combined_names)
        position, target_yaw, frame, found = combined_math.target(self.scene)
        body, head = character_import.spawn_character(self.sized_mesh, self.scale)
        feet, anim_yaw = animation_at(self.body_anim, frame, self.scale)
        x, y, yaw = combined_math.place_actor(position[:2], target_yaw, feet, anim_yaw)
        body.set_actor_location(unreal.Vector(x, y, 0.0), False, False)
        body.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), False)
        if not found:
            self.warnings.append(WARN_FALLBACK)
        self.placed = {"found": found, "frame": frame, "x": round(x, 1), "y": round(y, 1), "yaw": round(yaw, 1)}
        shoulders = {f: shoulders_at(self.body_anim, f, self.scale) for f in combined_math.track_frames(self.scene)}
        keys = combined_math.track_keys(self.scene, yaw, shoulders) if shoulders else []
        self.placed["track_keys"] = len(keys)
        self.cover_frame = frame

        seq = unreal.load_asset(seq_path)
        frames = int(self.scene["clip"]["frame_count"])
        character_import.add_animation_tracks(seq, body, head, self.body_anim, face_anim, frames, keys, yaw)
        character_import.add_player(seq)
        levels.save_current_level()
        self.sequence_asset = seq
        return seq.get_path_name()

    # --- the cover image, then finish ---
    # A scene capture at Film_Camera renders off-screen: an unattended editor's viewport may never be drawn.
    def _done(self):
        self.result.update(level=self.combined_names.level, placed=self.placed, cover_unreal=None)
        try:
            unreal.LevelSequenceEditorBlueprintLibrary.open_level_sequence(self.sequence_asset)
            unreal.LevelSequenceEditorBlueprintLibrary.set_current_time(self.cover_frame)
        except Exception as exc:
            self._cover_finish(None, exc)
            return
        self.cover_started = time.monotonic()
        self.cover_handle = unreal.register_slate_post_tick_callback(self._cover_tick)

    def _cover_tick(self, _delta):
        if time.monotonic() - self.cover_started < SETTLE_S:  # let the scrubbed pose reach the meshes
            return
        unreal.unregister_slate_post_tick_callback(self.cover_handle)
        self.cover_handle = None
        try:
            self._cover_finish(self._capture(), None)
        except Exception as exc:
            self._cover_finish(None, exc)

    def _capture(self) -> str:
        actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        cam = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == "Film_Camera")
        fov, width, height = combined_math.cover_view(self.scene["camera"], self.cover_frame)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        target = unreal.RenderingLibrary.create_render_target2d(world, width, height,
                                                                unreal.TextureRenderTargetFormat.RTF_RGBA8)
        capture = actors.spawn_actor_from_class(unreal.SceneCapture2D, cam.get_actor_location(),
                                                cam.get_actor_rotation())
        try:
            comp = capture.capture_component2d
            comp.set_editor_property("fov_angle", fov)
            comp.set_editor_property("texture_target", target)
            comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
            comp.set_editor_property("capture_every_frame", False)
            comp.capture_scene()
            unreal.RenderingLibrary.export_render_target(world, target, self.saved_dir, "cover_unreal.png")
        finally:
            actors.destroy_actor(capture)
        path = os.path.join(self.saved_dir, "cover_unreal.png").replace("\\", "/")
        if not os.path.isfile(path):
            raise RuntimeError(f"no image was written to {path}")
        return path

    def _cover_finish(self, path, exc):
        if exc is not None:
            unreal.log_warning(f"ClappeReal: {WARN_COVER}: {exc}")
            self.warnings.append(WARN_COVER)
        try:
            unreal.LevelSequenceEditorBlueprintLibrary.close_level_sequence()
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        except Exception:
            pass
        self.result["cover_unreal"] = path
        self.lap("cover")
        self._finish(True, "")


def run_request(request: dict, quit_when_done: bool):
    """request: video, combined (stage 1 result.json of python -m clappereal_scene.combined), optional time."""
    build = CombinedBuild(request, quit_when_done)
    character_import._active.append(build)
    try:
        build.start()
    except Exception as exc:
        build._finish(False, str(exc))
    return build
