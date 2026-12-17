"""Run by the editor on every startup: if scripts/run-scene.ps1 or run-sequence1/2/3.ps1 left a request file, start that pipeline.

-ExecutePythonScript can't be used: UE 5.9 closes the editor as soon as the script returns, while the pipeline runs for minutes on ticks.
"""
import json
import os

import unreal

REQUEST = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ClappeReal", "request.json"
)

if os.path.isfile(REQUEST):
    with open(REQUEST, encoding="utf-8-sig") as fh:
        _request = json.load(fh)
    os.remove(REQUEST)  # so it doesn't run again on the next startup

    def _start(_delta):
        unreal.unregister_slate_post_tick_callback(_handle)
        if "combined" in _request:  # the combined level: scripts/run-scene.ps1 already ran stage 1
            from clappereal import combined_import

            combined_import.run_request(_request, True)
            return
        if "character" in _request:  # Sequence 2: scripts/run-sequence2.ps1 already measured the performer
            from clappereal import character_import

            character_import.run_request(_request, True)
            return
        if "scene" in _request:  # Sequence 1: scripts/run-sequence1.ps1 already ran stage 1
            from clappereal import scene_import

            scene_import.run_request(_request, True)
            return
        from clappereal import pipeline

        pipeline.run(_request["video"], _request.get("target") or pipeline.DEFAULT_TARGET, True)

    _handle = unreal.register_slate_post_tick_callback(_start)
