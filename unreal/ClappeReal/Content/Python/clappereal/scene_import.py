"""Sequence 1 stage 2: build an Unreal level from scene.json: the blockout, the film camera with its moves, and the source video."""
import json
import os
import time
from datetime import datetime

import unreal

from clappereal import naming, pipeline, stats
from clappereal.scene_math import actor_label, frame_rate, part_transform, part_yaw, to_unreal, to_unreal_dir

CUBE = "/Engine/BasicShapes/Cube"


def _spawn(cls, location, rotation=(0.0, 0.0, 0.0), label=None):  # rotation: (roll, pitch, yaw)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(*location), unreal.Rotator(*rotation))
    if label:
        actor.set_actor_label(label)
    return actor


def _camera_rotation(frame: dict) -> unreal.Rotator:
    return unreal.MathLibrary.make_rot_from_xz(unreal.Vector(*to_unreal_dir(frame["forward"])),
                                               unreal.Vector(*to_unreal_dir(frame["up"])))


def _blockout(parts: list) -> None:
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cube = unreal.load_asset(CUBE)
    for p in parts:
        location, scale = part_transform(p)
        actor = actors.spawn_actor_from_object(cube, unreal.Vector(*location), unreal.Rotator(0, 0, part_yaw(p)))
        actor.set_actor_scale3d(unreal.Vector(*scale))
        actor.set_actor_label(actor_label(p))
        actor.set_folder_path("Blockout")
        actor.tags = [p["kind"], p["label"]] + (["estimated"] if p.get("estimated") else [])


def _film_camera(camera: dict):
    frames = camera["frames"]
    first = frames[0]
    cam = _spawn(unreal.CineCameraActor, to_unreal(first["position"]), label="Film_Camera")
    cam.set_actor_rotation(_camera_rotation(first), False)
    comp = cam.get_cine_camera_component()
    filmback = comp.get_editor_property("filmback")
    filmback.set_editor_property("sensor_width", float(camera["sensor_width_mm"]))
    filmback.set_editor_property("sensor_height", float(camera["sensor_height_mm"]))
    comp.set_editor_property("filmback", filmback)
    focus = comp.get_editor_property("focus_settings")
    focus.set_editor_property("focus_method", unreal.CameraFocusMethod.DISABLE)
    comp.set_editor_property("focus_settings", focus)
    comp.set_editor_property("current_focal_length", sum(f["focal_mm"] for f in frames) / len(frames))
    return cam


def _sequence(path: str, cam, camera: dict, clip: dict):
    folder, name = os.path.split(path)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.LevelSequence,
                                                                  unreal.LevelSequenceFactoryNew())
    num, den = frame_rate(clip["fps"])
    seq.set_display_rate(unreal.FrameRate(num, den))
    seq.set_tick_resolution(unreal.FrameRate(num, den))  # keys land on whole video frames
    seq.set_playback_start(0)
    seq.set_playback_end(int(clip["frame_count"]))

    binding = seq.add_possessable(cam)
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    section = track.add_section()
    section.set_range(0, int(clip["frame_count"]))
    channels = section.get_all_channels()  # location x y z, rotation roll pitch yaw, scale x y z
    for f in camera["frames"]:
        at = unreal.FrameNumber(int(f["frame"]))
        loc, rot = to_unreal(f["position"]), _camera_rotation(f)
        for ch, value in zip(channels[:6], (*loc, rot.roll, rot.pitch, rot.yaw)):
            ch.add_key(at, value)

    cut_track = seq.add_track(unreal.MovieSceneCameraCutTrack)
    cut = cut_track.add_section()
    cut.set_range(0, int(clip["frame_count"]))
    cut.set_camera_binding_id(seq.get_binding_id(binding))
    unreal.EditorAssetLibrary.save_asset(seq.get_path_name(), only_if_is_dirty=False)
    return seq


def _media_plate(video: str, parts: list) -> None:
    floor = next((p for p in parts if p["kind"] == "floor"), None)
    left = (floor["center"][0] - floor["size"][0] / 2) if floor else 0.0
    y = floor["center"][1] if floor else 3.0
    plate = _spawn(unreal.MediaPlate, to_unreal([left - 2.0, y, 1.1]), label="Source_Video")
    plate.set_actor_scale3d(unreal.Vector(3, 3, 3))
    media = plate.media_plate_component
    media.set_editor_property("loop", True)
    media.set_editor_property("auto_play", True)
    media.set_enable_audio(False)
    media.select_external_media(video)
    media.open()
    media.play()


def build(video: str, scene: dict, names: naming.SceneRunNames) -> str:
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not levels.new_level(names.level):
        raise RuntimeError(f"Could not create level: {names.level}")
    _spawn(unreal.DirectionalLight, (0, 0, 500), (0, -45, 30), "Sun")
    _spawn(unreal.SkyLight, (0, 0, 400), label="Sky_Light")
    _spawn(unreal.SkyAtmosphere, (0, 0, 0), label="Atmosphere")
    _blockout(scene["parts"])
    cam = _film_camera(scene["camera"])
    seq = _sequence(names.sequence, cam, scene["camera"], scene["clip"])
    _media_plate(video, scene["parts"])
    levels.save_current_level()
    return seq.get_path_name()


def run_request(request: dict, quit_when_done: bool):
    """request: video, scene (scene.json path), result (stage 1 result.json path), optional time (yyyyMMdd_HHmmss)."""
    start = time.monotonic()
    result = {"kind": "scene", "video": request.get("video"), "ok": False, "error": "", "warnings": []}
    try:
        with open(request["result"], encoding="utf-8") as fh:
            stage1 = json.load(fh)
        if not stage1.get("ok"):
            raise RuntimeError(stage1.get("error") or "stage 1 failed")
        with open(request["scene"], encoding="utf-8") as fh:
            scene = json.load(fh)
        video = naming.validate_video(request["video"])
        when = naming.run_time(request["time"]) if request.get("time") else datetime.now()
        names = naming.scene_run_names(video, when)
        result["sequence"] = build(video, scene, names)
        result.update(ok=True, level=names.level, take=names.take, flagged=stage1.get("flagged", []),
                      warnings=[f"{n} does not line up with the video" for n in stage1.get("flagged", [])])
        result["timings_s"] = dict(stage1.get("timings_s", {}), build=round(time.monotonic() - start, 1))
        result["total_s"] = round(sum(result["timings_s"].values()), 1)
    except Exception as exc:  # reported in last_run.json, which run-sequence1.ps1 reads
        result["error"] = str(exc)
    result["machine"] = stats.machine_info(unreal.SystemLibrary.get_engine_version())
    result["finished_at"] = datetime.now().isoformat(timespec="seconds")
    pipeline._report(result, quit_when_done)
    return result
