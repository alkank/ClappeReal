"""cover.jpg: the film frame beside the new scene seen through Film_Camera at the same frame."""
import os

import bpy

from . import build_scene, jobs, runner


def render(scene, frame: int, png: str) -> None:
    """Film_Camera at clip frame `frame`, rendered with Workbench at the film's size (set by the build)."""
    shot0 = scene.get("clappereal_shot_start", None)
    if shot0 is None:
        raise RuntimeError("this scene was not built by ClappeReal")
    engine, current = scene.render.engine, scene.frame_current
    filepath, fmt = scene.render.filepath, scene.render.image_settings.file_format
    try:
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.frame_set(build_scene.blender_frame(frame, shot0))
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = png
        with bpy.context.temp_override(scene=scene):
            bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        scene.render.engine, scene.render.filepath = engine, filepath
        scene.render.image_settings.file_format = fmt
        scene.frame_set(current)


def make(folder: str, video: str, scene, frame: int, out_dir: str, warnings: list) -> str | None:
    """Renders and runs stage 1's cover step. cover.jpg's path, or None with a warning: the run goes on."""
    try:
        png, jpg = os.path.join(out_dir, "blender_view.png"), os.path.join(out_dir, "cover.jpg")
        render(scene, frame, png)
        ok, output = runner.run_quick(jobs.cover_args(jobs.python_exe(folder), video, frame, png, jpg),
                                      os.path.join(folder, "scene"))
        if not ok or not os.path.isfile(jpg):
            raise RuntimeError(output.splitlines()[-1] if output else "the cover step failed")
        return jpg
    except Exception as e:  # noqa: BLE001 - any failure here only costs the cover
        warnings.append(f"no cover: {e}")
        return None
