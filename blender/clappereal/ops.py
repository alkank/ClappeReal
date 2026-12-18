"""File > ClappeReal: whole scene from a video, set up stage 1, settings; the run beside Blender and its summary."""
import atexit
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime

import bpy
from bpy.app.handlers import persistent

from . import build_scene, cover, files, jobs, prefs, runner

SAM_REPO = "https://github.com/facebookresearch/sam-3d-body"
SAM_COMMIT = "b5c765a0d89d789985e186d396315e7590887b94"
ACCESS_URL = "https://huggingface.co/facebook/sam-3d-body-vith"
LOW_GPU_MB = 5000

_summary = {"title": "ClappeReal", "text": "", "cover": None, "folder": None}


def show(text: str, cover_path: str | None = None, folder: str | None = None, title: str = "ClappeReal") -> None:
    print(text)
    _summary.update(title=title, text=text, cover=cover_path, folder=folder)
    if not bpy.app.background:
        bpy.ops.clappereal.summary("INVOKE_DEFAULT")


def cancel_cleanup(out_dir: str) -> None:
    shutil.rmtree(out_dir, ignore_errors=True)


_active = {"job": None, "out": None}  # the one stage-1 run going beside Blender


def track(job, out_dir: str) -> None:
    _active.update(job=job, out=out_dir)
    CLAPPEREAL_OT_start_run.running = True


def release() -> None:
    """The run ended on its own: forget it without killing anything."""
    _active.update(job=None, out=None)
    CLAPPEREAL_OT_start_run.running = False


def stop_active() -> bool:
    """Kill the run's process tree and delete its folder. True if a run was going."""
    job, out = _active["job"], _active["out"]
    release()
    if job is not None:
        job.cancel()
    if out:
        cancel_cleanup(out)
    return job is not None


@persistent
def on_load_pre(*_args):
    """Opening or resetting a file drops the run's modal handler: stop the run with it."""
    stop_active()


atexit.register(stop_active)  # quitting Blender must not leave stage 1 holding the GPU


def finish_run(folder: str, video: str, out_dir: str, name: str):
    """After stage 1 succeeded: the scene, the cover and the summary text."""
    result = files.load_result(os.path.join(out_dir, "result.json"))
    built = build_scene.build(out_dir, name)
    jpg = cover.make(folder, jobs.clip_for(result, video), built.scene, built.cover_frame, out_dir, built.warnings)
    person = files.load_character(os.path.join(out_dir, "character", "character.json"))
    return jobs.summary_text(result, built.scene.name, jpg, person, built.warnings), jpg, built.scene


def _free_gpu_mb() -> int | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=10, creationflags=runner.NO_WINDOW).stdout
        return jobs.free_gpu_mb(out)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _folder(context) -> str:
    return bpy.path.abspath(prefs.get_prefs(context).folder).rstrip("\\/")


class CLAPPEREAL_OT_whole_scene(bpy.types.Operator):
    """Run stage 1 on a film clip and build the room, the camera and the animated mannequin"""
    bl_idname = "clappereal.whole_scene"
    bl_label = "Whole scene from video..."

    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_glob: bpy.props.StringProperty(default=";".join("*" + e for e in jobs.VIDEO_EXTENSIONS), options={"HIDDEN"})

    def invoke(self, context, event):
        if CLAPPEREAL_OT_start_run.running:
            self.report({"ERROR"}, "A ClappeReal run is already going: wait for it to finish.")
            return {"CANCELLED"}
        problem = jobs.check_folder(_folder(context))
        if problem:
            self.report({"ERROR"}, problem)
            return {"CANCELLED"}
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not os.path.isfile(self.filepath):
            return {"CANCELLED"}
        return bpy.ops.clappereal.start_run("INVOKE_DEFAULT", filepath=self.filepath)


class CLAPPEREAL_OT_start_run(bpy.types.Operator):
    """Stage 1 beside Blender: the status bar shows progress, Esc cancels"""
    bl_idname = "clappereal.start_run"
    bl_label = "ClappeReal: run stage 1"
    bl_options = {"INTERNAL"}

    filepath: bpy.props.StringProperty(subtype="FILE_PATH", options={"HIDDEN"})
    running = False

    def invoke(self, context, event):
        free = _free_gpu_mb()
        if free is not None and free < LOW_GPU_MB:
            return context.window_manager.invoke_confirm(
                self, event, title="ClappeReal", confirm_text="Run anyway",
                message=f"Only {free / 1024:.1f} GB of GPU memory is free: close other GPU apps. Run anyway?")
        return self.execute(context)

    def execute(self, context):
        if CLAPPEREAL_OT_start_run.running:
            self.report({"ERROR"}, "A ClappeReal run is already going: wait for it to finish.")
            return {"CANCELLED"}
        p = prefs.get_prefs(context)
        self.folder = _folder(context)
        output = bpy.path.abspath(p.output_folder) or os.path.join(os.path.expanduser("~"), "Documents", "ClappeReal")
        self.out_dir = jobs.out_dir(output, self.filepath, datetime.now())
        os.makedirs(self.out_dir, exist_ok=True)
        self.job = runner.Stage1()
        self.job.start(jobs.stage1_args(jobs.python_exe(self.folder), self.filepath, self.out_dir),
                       os.path.join(self.folder, "scene"), os.path.join(self.out_dir, "stage1.log"))
        self.started = time.monotonic()
        track(self.job, self.out_dir)
        wm = context.window_manager
        self.timer = wm.event_timer_add(0.5, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _end(self, context):
        for clear in (lambda: context.window_manager.event_timer_remove(self.timer),
                      lambda: context.workspace.status_text_set(None)):
            try:
                clear()
            except (AttributeError, ReferenceError, RuntimeError, ValueError):
                pass  # the window or workspace is already gone

    def cancel(self, context):
        """Blender drops this handler (a file is opened, the window closes): stop the run too."""
        if _active["job"] is self.job:
            stop_active()
        self._end(context)

    def modal(self, context, event):
        if _active["job"] is not self.job:  # stopped from File > ClappeReal > Cancel run
            self._end(context)
            self.report({"WARNING"}, "ClappeReal: cancelled")
            return {"CANCELLED"}
        if event.type == "ESC" and event.value == "PRESS":
            bpy.ops.clappereal.cancel_run("INVOKE_DEFAULT")  # asks first; Esc still reaches the editor
            return {"PASS_THROUGH"}
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        code = self.job.poll()
        if code is None:
            s = int(time.monotonic() - self.started)
            line = self.job.last_line()[:90]
            context.workspace.status_text_set(f"ClappeReal stage 1  {s // 60:02d}:{s % 60:02d}  {line}   (Esc or File > ClappeReal > Cancel run)")
            return {"PASS_THROUGH"}
        release()
        self._end(context)
        result_path = os.path.join(self.out_dir, "result.json")
        result = files.load_result(result_path) if os.path.isfile(result_path) else {}
        if code != 0 or not result.get("ok"):
            error = f"ClappeReal: {result['error']}\n\n" if result.get("error") else ""
            show(error + f"Stage 1 stopped (exit {code}). Last lines of {self.job.log_path}:\n\n"
                 + "\n".join(runner.tail(self.job.log_path, 15)), folder=self.out_dir, title="ClappeReal: failed")
            return {"CANCELLED"}
        try:
            text, jpg, _ = finish_run(self.folder, self.filepath, self.out_dir, jobs.stem(self.filepath))
        except Exception as e:  # noqa: BLE001 - shown to the user instead of a traceback
            show(f"ClappeReal: {e}", folder=self.out_dir, title="ClappeReal: failed")
            return {"CANCELLED"}
        show(text, jpg, self.out_dir)
        return {"FINISHED"}


class CLAPPEREAL_OT_cancel_run(bpy.types.Operator):
    """Stop stage 1 and delete this run's files"""
    bl_idname = "clappereal.cancel_run"
    bl_label = "Cancel run"

    @classmethod
    def poll(cls, context):
        return _active["job"] is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event, title="ClappeReal", confirm_text="Cancel run",
                                                     message="Stop stage 1 and delete this run's files?")

    def execute(self, context):
        if not stop_active():
            return {"CANCELLED"}
        self.report({"WARNING"}, "ClappeReal: cancelled")
        return {"FINISHED"}


class CLAPPEREAL_OT_summary(bpy.types.Operator):
    """What ClappeReal measured and built"""
    bl_idname = "clappereal.summary"
    bl_label = "ClappeReal"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=620)

    def draw(self, context):
        col = self.layout.column(align=True)
        col.label(text=_summary["title"])
        for line in _summary["text"].splitlines() or [""]:
            col.label(text=line)
        row = self.layout.row()
        if _summary["cover"]:
            row.operator("wm.path_open", text="Open cover").filepath = _summary["cover"]
        if _summary["folder"] and os.path.isdir(_summary["folder"]):
            row.operator("wm.path_open", text="Show stage-1 files").filepath = _summary["folder"]

    def execute(self, context):
        return {"FINISHED"}


def setup_script(folder: str) -> str:
    """Stage 1's environment, then SAM 3D Body's code at the tested commit (as the Unity package's)."""
    scene = os.path.join(folder, "scene").replace("%", "%%")
    return "\r\n".join([
        "@echo off", "chcp 65001 >nul",
        f'cd /d "{scene}" || goto :fail',
        "uv sync --locked || goto :fail",
        'if not exist "vendor\\sam-3d-body\\sam_3d_body" (',
        f"  git clone {SAM_REPO} vendor\\sam-3d-body || goto :fail",
        ")",
        f"git -C vendor\\sam-3d-body checkout -q {SAM_COMMIT} || goto :fail",
        "echo.", "echo Stage 1 is set up. You can close this window.", "goto :eof",
        ":fail", "echo.", "echo Set up stopped: see the message above.", ""])


class CLAPPEREAL_OT_setup_stage1(bpy.types.Operator):
    """Install stage 1's Python environment and SAM 3D Body's code in a command window"""
    bl_idname = "clappereal.setup_stage1"
    bl_label = "Set up stage 1..."

    def execute(self, context):
        folder = _folder(context)
        problem = jobs.check_folder(folder)
        if problem and not problem.startswith("Stage 1 is not set up"):
            self.report({"ERROR"}, problem)
            return {"CANCELLED"}
        for tool in ("uv", "git"):
            if shutil.which(tool) is None:
                self.report({"ERROR"}, f"{tool} is not on PATH. Install it, restart Blender, then try again.")
                return {"CANCELLED"}
        script = os.path.join(tempfile.gettempdir(), "clappereal_setup_stage1.cmd")
        with open(script, "w", encoding="utf-8", newline="") as fh:
            fh.write(setup_script(folder))
        subprocess.Popen(["cmd.exe", "/k", script], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        hf = os.path.join(folder, "scene", ".venv", "Scripts", "hf.exe")
        show("Stage 1 is being set up in the command window (a few GB the first time).\n"
             "The body-motion model, SAM 3D Body, needs Hugging Face access once:\n"
             f"1. Request access at {ACCESS_URL} (signed in to Hugging Face).\n"
             f'2. When it is granted, run in a terminal:  "{hf}" auth login\n'
             "Then use File > ClappeReal > Whole scene from video.")
        return {"FINISHED"}


class CLAPPEREAL_OT_settings(bpy.types.Operator):
    """Choose your ClappeReal folder and where stage 1's files go"""
    bl_idname = "clappereal.settings"
    bl_label = "Settings..."

    def execute(self, context):
        bpy.ops.preferences.addon_show(module=prefs.ClappeRealPreferences.bl_idname)
        return {"FINISHED"}


class TOPBAR_MT_file_clappereal(bpy.types.Menu):
    bl_label = "ClappeReal"

    def draw(self, context):
        layout = self.layout
        layout.operator_context = "INVOKE_DEFAULT"
        layout.operator(CLAPPEREAL_OT_whole_scene.bl_idname)
        if _active["job"] is not None:
            layout.operator(CLAPPEREAL_OT_cancel_run.bl_idname)
        layout.separator()
        layout.operator(CLAPPEREAL_OT_setup_stage1.bl_idname)
        layout.operator(CLAPPEREAL_OT_settings.bl_idname)


def menu_entry(self, context):
    self.layout.menu(TOPBAR_MT_file_clappereal.__name__)


classes = (CLAPPEREAL_OT_whole_scene, CLAPPEREAL_OT_start_run, CLAPPEREAL_OT_cancel_run, CLAPPEREAL_OT_summary, CLAPPEREAL_OT_setup_stage1,
           CLAPPEREAL_OT_settings, TOPBAR_MT_file_clappereal)
