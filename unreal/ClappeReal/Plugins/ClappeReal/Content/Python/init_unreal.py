"""Run by the editor on every startup: if scripts/run-scene.ps1 or run-sequence1/2/3.ps1 left a request file, start that pipeline.

-ExecutePythonScript can't be used: UE 5.9 closes the editor as soon as the script returns, while the pipeline runs for minutes on ticks.
"""
import json
import os

import unreal

REQUEST = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ClappeReal", "request.json"
)

try:  # Tools > ClappeReal
    from clappereal import plugin_menu

    plugin_menu.register()
except Exception as _exc:  # never block the editor's start-up
    unreal.log_error(f"ClappeReal: the menu could not be added: {_exc}")

if os.path.isfile(REQUEST):
    with open(REQUEST, encoding="utf-8-sig") as fh:
        _request = json.load(fh)
    os.remove(REQUEST)  # so it doesn't run again on the next startup

    # keep_open: the plugin's "Restart editor" run; the editor stays open with the finished level.
    _quit = not _request.get("keep_open")

    def _start(_delta):
        unreal.unregister_slate_post_tick_callback(_handle)
        if "error" in _request:  # the script's stage 1 failed while the editor was closed
            unreal.log_error(_request["error"])
            unreal.EditorDialog.show_message("ClappeReal", _request["error"], unreal.AppMsgType.OK)
            return
        if "combined" in _request:  # the combined level: scripts/run-scene.ps1 already ran stage 1
            from clappereal import combined_import

            combined_import.run_request(_request, _quit)
            return
        if "character" in _request:  # Sequence 2: scripts/run-sequence2.ps1 already measured the performer
            from clappereal import character_import

            character_import.run_request(_request, _quit)
            return
        if "scene" in _request:  # Sequence 1: scripts/run-sequence1.ps1 already ran stage 1
            from clappereal import scene_import

            scene_import.run_request(_request, _quit)
            return
        from clappereal import pipeline

        pipeline.run(_request["video"], _request.get("target") or pipeline.DEFAULT_TARGET, _quit)

    _handle = unreal.register_slate_post_tick_callback(_start)
