"""The combined level (scripts/run-scene.ps1): Sequence 1's blockout and Film_Camera, with Sequence 2's sized
character standing where the performer stands, and a cover screenshot through Film_Camera."""
import json
import os
import time
from datetime import datetime

import unreal

from . import character_import, combined_math, naming, scene_import

COVER_SIZE = (1280, 720)
COVER_WAIT_S = 60.0
SETTLE_S = 1.0  # let the viewport draw the scrubbed frame before the screenshot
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


class CombinedBuild(character_import.CharacterBuild):
    def __init__(self, request: dict, quit_when_done: bool):
        with open(request["combined"], encoding="utf-8") as fh:
            stage1 = json.load(fh)
        request = dict(request, result=request["combined"], character=stage1.get("character") or "")
        super().__init__(request, quit_when_done)
        self.result["kind"] = "combined"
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
        self.cover_frame = frame

        seq = unreal.load_asset(seq_path)
        frames = int(self.scene["clip"]["frame_count"])
        character_import.add_animation_tracks(seq, body, head, self.body_anim, face_anim, frames)
        character_import.add_player(seq)
        levels.save_current_level()
        self.sequence_asset = seq
        return seq.get_path_name()

    # --- the cover screenshot, then finish ---
    def _done(self):
        self.result.update(level=self.combined_names.level, placed=self.placed, cover_unreal=None)
        try:
            actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
            cam = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == "Film_Camera")
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).pilot_level_actor(cam)
            unreal.LevelSequenceEditorBlueprintLibrary.open_level_sequence(self.sequence_asset)
            unreal.LevelSequenceEditorBlueprintLibrary.set_current_time(self.cover_frame)
        except Exception as exc:
            self._cover_failed(exc)
            return
        self.cover_path = os.path.join(self.saved_dir, "cover_unreal.png").replace("\\", "/")
        self.cover_started = time.monotonic()
        self.cover_task = None
        self.cover_handle = unreal.register_slate_post_tick_callback(self._cover_tick)

    def _cover_tick(self, _delta):
        try:
            waited = time.monotonic() - self.cover_started
            if self.cover_task is None:
                if waited >= SETTLE_S:
                    self.cover_task = unreal.AutomationLibrary.take_high_res_screenshot(*COVER_SIZE, self.cover_path)
                return
            if self.cover_task.is_task_done() and os.path.isfile(self.cover_path):
                self._cover_finish(self.cover_path)
            elif waited > COVER_WAIT_S:
                self._cover_failed(TimeoutError(f"no screenshot after {COVER_WAIT_S:.0f} s"))
        except Exception as exc:
            self._cover_failed(exc)

    def _cover_failed(self, exc):
        unreal.log_warning(f"ClappeReal: {WARN_COVER}: {exc}")
        self.warnings.append(WARN_COVER)
        self._cover_finish(None)

    def _cover_finish(self, path):
        if self.cover_handle is not None:
            unreal.unregister_slate_post_tick_callback(self.cover_handle)
            self.cover_handle = None
        try:
            unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).eject_pilot_level_actor()
            unreal.LevelSequenceEditorBlueprintLibrary.close_level_sequence()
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
