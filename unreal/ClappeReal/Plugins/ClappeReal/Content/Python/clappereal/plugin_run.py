"""What the Tools > ClappeReal menu entries do: pick a video, run stage 1 beside the editor or restart it, build."""
import ctypes
import ctypes.wintypes as wt
import os
import shutil
import subprocess
import time
from datetime import datetime

import unreal

from . import jobs, plugin_finish, plugin_settings, run_modes

CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_CONSOLE = 0x00000010
UV_INSTALL = "https://docs.astral.sh/uv/getting-started/installation/"

_running = False  # one run at a time; plugin_finish.finish clears it when the build reports


def run_finished() -> None:
    global _running
    _running = False


def _say(text: str) -> None:
    unreal.log(f"ClappeReal: {text}")
    unreal.EditorDialog.show_message("ClappeReal", text, unreal.AppMsgType.OK)


class _OpenFileName(ctypes.Structure):
    _fields_ = [("lStructSize", wt.DWORD), ("hwndOwner", wt.HWND), ("hInstance", wt.HINSTANCE),
                ("lpstrFilter", wt.LPCWSTR), ("lpstrCustomFilter", wt.LPWSTR), ("nMaxCustFilter", wt.DWORD),
                ("nFilterIndex", wt.DWORD), ("lpstrFile", wt.LPWSTR), ("nMaxFile", wt.DWORD),
                ("lpstrFileTitle", wt.LPWSTR), ("nMaxFileTitle", wt.DWORD), ("lpstrInitialDir", wt.LPCWSTR),
                ("lpstrTitle", wt.LPCWSTR), ("Flags", wt.DWORD), ("nFileOffset", wt.WORD),
                ("nFileExtension", wt.WORD), ("lpstrDefExt", wt.LPCWSTR), ("lCustData", wt.LPARAM),
                ("lpfnHook", ctypes.c_void_p), ("lpTemplateName", wt.LPCWSTR), ("pvReserved", ctypes.c_void_p),
                ("dwReserved", wt.DWORD), ("FlagsEx", wt.DWORD)]


def pick_video():
    """The Windows open-file dialog; the chosen path, or None when cancelled."""
    buf = ctypes.create_unicode_buffer(1024)
    ofn = _OpenFileName()
    ofn.lStructSize = ctypes.sizeof(_OpenFileName)
    ofn.hwndOwner = ctypes.windll.user32.GetForegroundWindow()
    ofn.lpstrFilter = jobs.file_filter()
    ofn.lpstrFile = ctypes.cast(buf, wt.LPWSTR)
    ofn.nMaxFile = len(buf)
    ofn.lpstrTitle = "ClappeReal: choose a video"
    ofn.Flags = 0x00001000 | 0x00000800 | 0x00080000  # OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_EXPLORER
    if not ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
        return None
    return buf.value.replace("\\", "/")


def _free_gpu_mib():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, creationflags=CREATE_NO_WINDOW)
        return run_modes.free_memory_mib(out.stdout) if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _saved_dir() -> str:
    return os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ClappeReal")


def _build(kind: str, request: dict) -> None:
    if kind == "scene":
        from . import combined_import
        combined_import.run_request(request, False)
    elif kind == "room":
        from . import scene_import
        scene_import.run_request(request, False)
    else:
        from . import character_import
        character_import.run_request(request, False)


def _last_lines(path: str, n: int = 12) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return "".join(fh.readlines()[-n:]).strip()
    except OSError:
        return ""


def _run_stage1_here(kind: str, video: str, folder: str) -> bool:
    """Stage 1 as a child process behind a progress dialog with Cancel. True when it finished and the build started."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = jobs.out_dir(_saved_dir(), video, kind, stamp)
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "stage1.log")
    cmd = jobs.stage1_command(kind, plugin_settings.python_exe(folder), video, out)
    with open(log, "w", encoding="utf-8") as fh:
        proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=os.path.join(folder, "scene"),
                                creationflags=CREATE_NO_WINDOW)
    start = time.monotonic()
    cancelled = False
    with unreal.ScopedSlowTask(1, "ClappeReal: stage 1 is reading the video...") as task:
        task.make_dialog(True)
        while proc.poll() is None:
            if task.should_cancel():
                cancelled = True
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True,
                               creationflags=CREATE_NO_WINDOW)
                proc.wait()
                break
            task.enter_progress_frame(0, f"ClappeReal: stage 1 is reading the video ({int(time.monotonic() - start)} s)...")
            time.sleep(0.2)
    if cancelled:
        shutil.rmtree(out, ignore_errors=True)
        unreal.log("ClappeReal: cancelled; nothing was built")
        return False
    if proc.returncode != 0:
        _say(f"Stage 1 failed (exit {proc.returncode}). Log: {log}\n\n{_last_lines(log)}")
        return False
    _build(kind, jobs.request_for(kind, video, out, stamp, keep_open=True))
    return True


def _restart(kind: str, video: str, folder: str) -> bool:
    if not unreal.EditorLoadingAndSavingUtils.save_dirty_packages_with_dialog(True, True):
        unreal.log("ClappeReal: not saved; the editor stays open and nothing was run")
        return False
    project = unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path())
    engine = jobs.engine_root(unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_dir()))
    subprocess.Popen(jobs.restart_command(plugin_settings.script(folder, kind), video, project, engine, os.getpid()),
                     creationflags=CREATE_NEW_CONSOLE)
    unreal.SystemLibrary.quit_editor()
    return True


def start(kind: str) -> None:
    global _running
    if _running:
        _say("A ClappeReal run is already going; wait for it to finish.")
        return
    settings = plugin_finish.current_settings()
    if kind != "animation":
        problem = plugin_settings.check_folder(
            settings.folder, plugin_settings.kit_source(plugin_finish.plugin_dir()) is not None)
        if problem:
            unreadable = plugin_settings.read_error(plugin_finish.settings_path())
            _say(problem + (f"\n\n{unreadable}" if unreadable else ""))
            return
    video = pick_video()
    if not video:
        return
    _running = True
    try:
        if kind == "animation":
            from . import pipeline
            pipeline.run(video, pipeline.DEFAULT_TARGET, False)
            return
        mode, reason = run_modes.choose_mode(settings.mode, _free_gpu_mib())
        unreal.log(f"ClappeReal: {'keeping the editor open' if mode == 'keep_open' else 'restarting the editor'}: {reason}")
        started = _run_stage1_here(kind, video, settings.folder) if mode == "keep_open" else \
            _restart(kind, video, settings.folder)
        if not started:
            _running = False
    except Exception:
        _running = False
        raise


def setup_stage1() -> None:
    folder = plugin_finish.current_settings().folder
    plugin = plugin_finish.plugin_dir()
    appdata = os.environ.get("LOCALAPPDATA")
    if plugin_settings.is_kit(folder, plugin, appdata) and plugin_settings.kit_source(plugin):
        try:
            plugin_settings.install_kit(plugin_settings.kit_source(plugin), folder)
        except OSError as e:
            _say(f"Couldn't copy stage 1 to {folder} ({e}).")
            return
    if not folder or not os.path.isdir(os.path.join(folder, "scene")):
        _say(plugin_settings.check_folder(None, plugin_settings.kit_source(plugin) is not None))
        return
    if not shutil.which("uv"):
        _say(f"Setting up stage 1 needs uv. Install it ({UV_INSTALL}), restart the editor and try again.")
        return
    subprocess.Popen(["cmd", "/k", "uv", "sync", "--project", os.path.join(folder, "scene"), "--locked"],
                     creationflags=CREATE_NEW_CONSOLE)
    _say(f"Stage 1 is being set up in {folder}, in the console window that opened (a few minutes; the models "
         "download on the first run).")


def open_settings() -> None:
    path = plugin_finish.settings_path()
    settings = plugin_finish.current_settings()
    if not os.path.isfile(path):  # store only the mode: a derived folder would pin this version's kit
        plugin_settings.save(path, plugin_settings.Settings(folder=None, mode=settings.mode))
    kind = "the installed stage 1" if plugin_settings.is_kit(
        settings.folder, plugin_finish.plugin_dir(), os.environ.get("LOCALAPPDATA")) else "your clone"
    where = f"{settings.folder} ({kind})" if settings.folder else "(not set)"
    _say(f"ClappeReal folder: {where}\nStage 1 mode: {settings.mode} "
         f"({' / '.join(plugin_settings.MODES)})\n\nEdit and save: {path}\n(Windows paths are fine: C:\\clones\\ClappeReal)")
    os.startfile(path)
