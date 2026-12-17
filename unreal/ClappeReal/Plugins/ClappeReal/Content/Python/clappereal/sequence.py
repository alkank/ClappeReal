"""Comparison scene: a new level, the animated character, a Media Plate playing the video beside it, and a Level Sequence."""
import os

import unreal


def _spawn(cls, location, rotation=(0.0, 0.0, 0.0), label=None):  # rotation: (roll, pitch, yaw)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(*location), unreal.Rotator(*rotation))
    if label:
        actor.set_actor_label(label)
    return actor


def build_comparison_scene(animation, video_path: str, target_mesh, names, frame_rate) -> str:
    """names: naming.RunNames, frame_rate: unreal.FrameRate. Returns the Level Sequence path."""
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

    # The body solve walks the person along +Y; the camera looks from the front (toward -Y) and the video stands to the character's right.
    # unreal.Rotator order: (roll, pitch, yaw).
    character = _spawn(unreal.SkeletalMeshActor, (0, 0, 0), label="ClappeReal_Character")
    character.skeletal_mesh_component.set_skeletal_mesh_asset(target_mesh)
    _spawn(unreal.CameraActor, (130, 650, 140), (0, -5, -90), "Comparison_Camera")

    plate = _spawn(unreal.MediaPlate, (300, 0, 110), (0, 0, -90), "Source_Video")
    plate.set_actor_scale3d(unreal.Vector(3, 3, 3))
    media = plate.media_plate_component
    media.set_editor_property("loop", True)
    media.set_editor_property("auto_play", True)
    media.set_enable_audio(False)
    media.select_external_media(video_path)
    media.open()
    media.play()

    folder, name = os.path.split(names.sequence)
    sequence = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew()
    )
    frames = unreal.AnimationLibrary.get_num_frames(animation)
    sequence.set_display_rate(frame_rate)
    sequence.set_playback_start(0)
    sequence.set_playback_end(frames)

    binding = sequence.add_possessable(character)
    track = binding.add_track(unreal.MovieSceneSkeletalAnimationTrack)
    section = track.add_section()
    section.set_range(0, frames)
    params = section.get_editor_property("params")
    params.set_editor_property("animation", animation)
    section.set_editor_property("params", params)

    unreal.EditorAssetLibrary.save_asset(sequence.get_path_name(), only_if_is_dirty=False)
    levels.save_current_level()
    return sequence.get_path_name()
