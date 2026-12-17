"""Pipeline from video to body animation. Long steps don't block the editor: each tick polls the pending result."""
import json
import os
from datetime import datetime

import unreal

from clappereal import checks, naming, sequence, stats

# Full-body UE mannequin with a head, shipped with the MetaHuman body tracker plugin.
# (/MetaHumanBodyTracker/SKM_Body is a headless MetaHuman body and looks wrong in the comparison scene.)
DEFAULT_TARGET = "/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body.SKM_UEFN_Body"
_OUT_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ClappeReal")
RESULT_FILE = os.path.join(_OUT_DIR, "last_run.json")
RUNS_FILE = os.path.join(_OUT_DIR, "runs.jsonl")  # one line per run, for docs/performance.md


def _value(result) -> dict:
    raw = result.get_value_as_json_string()
    return json.loads(raw) if raw else {}


def _ref(value) -> str:
    return value.get("refPath", "") if isinstance(value, dict) else (value or "")


class Runner:
    def __init__(self, video_path: str, target_mesh_path: str = DEFAULT_TARGET, quit_when_done: bool = False,
                 names: naming.RunNames | None = None, on_done=None):
        """on_done(result): called instead of reporting (and quitting) when the body animation is exported; the
        Sequence 3 comparison level is then not built. names: asset names to use instead of naming.run_names()."""
        self.video = naming.validate_video(video_path)
        self.names = names or naming.run_names(self.video, datetime.now())
        self.on_done = on_done
        self.target_path = target_mesh_path
        self.quit_when_done = quit_when_done
        self.pending = None
        self.step = None
        self.handle = None
        self.warnings = []
        self.result = {"video": self.video, "take": self.names.take, "target": target_mesh_path}
        self.clock = None

    # --- pipeline ---
    def start(self):
        self.target = unreal.load_asset(self.target_path)
        if not isinstance(self.target, unreal.SkeletalMesh):
            raise checks.ClappeRealError(f"Target Skeletal Mesh not found: {self.target_path}")
        unreal.log(f"ClappeReal: processing {self.video} ({self.names.take})")
        self.clock = stats.StepClock()
        self.pending = unreal.CaptureManagerIngestBlueprintLibrary.start_mono_video_ingest(
            self.video, "", self.names.take, 1
        )
        self.step = self._after_ingest
        self.handle = unreal.register_slate_post_tick_callback(self._tick)

    def _tick(self, _delta):
        if self.pending is None or not self.pending.get_editor_property("is_complete"):
            return
        done, self.pending = self.pending, None
        try:
            self.step(done)
        except Exception as exc:  # any error stops the pipeline and is written to the result
            self._finish(False, str(exc))

    def _after_ingest(self, done):
        self.clock.lap("ingest")
        path = checks.check_ingest(done.get_editor_property("error"), _ref(_value(done).get("captureDataAssetPath")))
        self.footage = unreal.load_asset(path)
        self.result["captureData"] = path

        mha = unreal.get_editor_subsystem(unreal.MetaHumanAnimatorScriptingSubsystem)
        facts = mha.inspect_footage_for_performance(self.footage)
        views = list(facts.get_editor_property("views"))
        camera = checks.pick_view(
            [v.get_editor_property("index") for v in views],
            facts.get_editor_property("body_solve_available"),
            facts.get_editor_property("frame_count"),
        )
        self.frame_rate = views[0].get_editor_property("frame_rate")
        self.total_frames = facts.get_editor_property("frame_count")
        fps = self.frame_rate.numerator / max(self.frame_rate.denominator, 1)
        self.result["clip"] = {"frames": self.total_frames, "fps": round(fps, 3), "seconds": round(self.total_frames / fps, 2)}

        params = unreal.MetaHumanPerformanceParams()
        params.set_editor_property("input_type", unreal.MetaHumanPerformanceInputType.MONO_FOOTAGE)
        params.set_editor_property("camera_index", camera)
        params.set_editor_property("enable_options", [unreal.MetaHumanPerformanceSolveOption.BODY_TRACKING])
        params.set_editor_property("disable_options", [unreal.MetaHumanPerformanceSolveOption.FACE_TRACKING])
        params.set_editor_property("processing_frame_range", facts.get_editor_property("frame_range"))
        folder, perf_name = os.path.split(self.names.performance)
        location = unreal.MetaHumanAnimatorOutputLocation(package_path=folder, asset_name=perf_name)
        unreal.log("ClappeReal: body solve started (may take a few minutes)")
        self.pending = mha.generate_animation_from_footage(self.footage, params, location)
        self.step = self._after_generation

    def _after_generation(self, done):
        self.clock.lap("body_solve")
        value = _value(done)
        diagnostics = value.get("diagnostics", {})
        self.result["body_frames"] = diagnostics.get("framesWithBodyAnimationData", 0)
        self.warnings += checks.check_generation(
            done.get_editor_property("error"),
            value.get("animationDataStatus", ""),
            diagnostics.get("framesWithBodyAnimationData", 0),
            self.total_frames,
        )
        perf_path = _ref(value.get("performanceAssetPath"))
        self.result["performance"] = perf_path
        # Keep the solve on disk so the animation can be re-exported to another character later.
        for path in (self.result["captureData"], perf_path):
            unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)

        mha = unreal.get_editor_subsystem(unreal.MetaHumanAnimatorScriptingSubsystem)
        folder, anim_name = os.path.split(self.names.animation)
        options = unreal.MetaHumanPerformanceAnimationExportOptions()
        options.set_editor_property("asset_path", folder)
        options.set_editor_property("asset_name", anim_name)
        options.set_editor_property("export_face", False)
        options.set_editor_property("export_body", True)
        options.set_editor_property("target_skeleton_or_skeletal_mesh", self.target)
        exported = mha.export_performance_animation_sequence(unreal.load_asset(perf_path), options)
        checks.check_export(
            exported.get_editor_property("error_code").name,
            exported.get_editor_property("error_message"),
            exported.get_editor_property("exported_frame_count"),
        )
        animation = exported.get_editor_property("animation_sequence")
        self.result["animation"] = animation.get_path_name()
        self.clock.lap("export")
        if self.on_done is not None:  # the caller builds its own level
            self._finish(True, "")
            return

        self.result["sequence"] = sequence.build_comparison_scene(
            animation, self.video, self.target, self.names, self.frame_rate
        )
        self.clock.lap("scene")
        self.result["level"] = self.names.level
        self._finish(True, "")

    def _finish(self, ok: bool, error: str):
        if self.handle is not None:
            unreal.unregister_slate_post_tick_callback(self.handle)
            self.handle = None
        self.result.update({"ok": ok, "error": error, "warnings": self.warnings})
        if self.clock is not None:
            self.result["timings_s"] = self.clock.timings
            self.result["total_s"] = self.clock.total
            self.result["machine"] = stats.machine_info(unreal.SystemLibrary.get_engine_version())
            self.result["finished_at"] = datetime.now().isoformat(timespec="seconds")
        if self.on_done is not None:
            self.on_done(self.result)
            return
        _report(self.result, self.quit_when_done)


def _report(result: dict, quit_when_done: bool):
    os.makedirs(os.path.dirname(RESULT_FILE), exist_ok=True)
    with open(RESULT_FILE, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    if "timings_s" in result:
        with open(RUNS_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(result, ensure_ascii=False) + "\n")
    if result["ok"]:
        unreal.log(f"ClappeReal: done in {result.get('total_s', '?')} s {result.get('timings_s', {})}. Sequence: {result['sequence']}")
        for w in result.get("warnings", []):
            unreal.log_warning(f"ClappeReal: {w}")
    else:
        unreal.log_error(f"ClappeReal: {result['error']}")
    if quit_when_done:
        unreal.SystemLibrary.quit_editor()
        return
    try:  # the editor stays open (a plugin run): cover, finished level and summary in the editor
        from . import plugin_finish

        plugin_finish.finish(result)
    except Exception as exc:  # the run itself is done and saved; never fail it here
        unreal.log_error(f"ClappeReal: could not show the summary: {exc}")


_active = []  # keeps each Runner alive while its tick callback runs


def run(video_path: str, target_mesh_path: str = DEFAULT_TARGET, quit_when_done: bool = False,
        names: naming.RunNames | None = None, on_done=None):
    try:
        runner = Runner(video_path, target_mesh_path, quit_when_done, names, on_done)
    except ValueError as exc:  # video missing or of an unsupported type
        failed = {"video": video_path, "ok": False, "error": str(exc), "warnings": []}
        if on_done is not None:
            on_done(failed)
        else:
            _report(failed, quit_when_done)
        return None
    _active.append(runner)
    try:
        runner.start()
    except Exception as exc:
        runner._finish(False, str(exc))
    return runner
