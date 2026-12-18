"""The end of a run that leaves the editor open: the cover, the finished level and the summary the scripts print."""
import os
import subprocess

import unreal

from . import jobs, plugin_settings

CREATE_NO_WINDOW = 0x08000000
COVER_TIMEOUT_S = 60


def plugin_dir() -> str:
    """<...>/Plugins/ClappeReal (this file is Content/Python/clappereal/plugin_finish.py)."""
    return os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def settings_path() -> str:
    saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
    return os.path.join(saved, "Config", "ClappeReal.json")


def current_settings() -> plugin_settings.Settings:
    unreadable = plugin_settings.read_error(settings_path())
    if unreadable:
        unreal.log_warning(f"ClappeReal: {unreadable}")
    return plugin_settings.load(settings_path(), plugin_dir(), os.environ.get("LOCALAPPDATA"))


def _compose_cover(result: dict) -> str:
    """cover.jpg next to cover_unreal.png, from the venv Python; "" (and a warning) when it can't be made."""
    shot = result.get("cover_unreal")
    if not shot or not result.get("placed"):
        return ""
    folder = current_settings().folder
    out = os.path.join(os.path.dirname(shot), "cover.jpg")
    try:
        problem = plugin_settings.check_folder(folder, plugin_settings.kit_source(plugin_dir()) is not None)
        if problem:
            raise RuntimeError(problem)
        cmd = jobs.cover_command(plugin_settings.python_exe(folder), result["video"], result["placed"]["frame"], shot, out)
        done = subprocess.run(cmd, capture_output=True, timeout=COVER_TIMEOUT_S, creationflags=CREATE_NO_WINDOW)
        if done.returncode != 0:
            raise RuntimeError(done.stderr.decode("utf-8", "replace").strip()[-300:])
        return out
    except Exception as exc:  # the level is fine without the cover
        result.setdefault("warnings", []).append(f"the cover image could not be composed ({exc})")
        return ""


def _open_level(level: str) -> None:
    subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world is None or world.get_path_name().split(".")[0] != level:
        subsystem.load_level(level)


def finish(result: dict) -> None:
    from . import plugin_run

    plugin_run.run_finished()
    cover = _compose_cover(result) if result.get("ok") else ""
    if result.get("ok") and result.get("level"):
        _open_level(result["level"])
    text = jobs.summary_text(result, cover=cover)
    for line in text.splitlines():
        (unreal.log if result.get("ok") else unreal.log_error)(line)
    unreal.EditorDialog.show_message("ClappeReal", text, unreal.AppMsgType.OK)
