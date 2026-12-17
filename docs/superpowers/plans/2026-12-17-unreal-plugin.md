# ClappeReal Unreal Plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ClappeReal becomes a Python-only Unreal plugin with a Tools ▸ ClappeReal menu that runs the four pipelines from inside the editor, keeping the editor open when the GPU allows and restarting it otherwise.

**Architecture:** The Unreal Python moves from the sample project into `unreal/ClappeReal/Plugins/ClappeReal/Content/Python`, so it is the one copy of the code. Pure modules with no `import unreal` (settings, mode choice, jobs) carry the logic and the unit tests. Two thin Unreal modules hold the menu, the dialogs and the two run paths. The `run-*.ps1` scripts gain `-Project` and `-KeepOpen` for the restart path and stay unchanged without them.

**Tech Stack:** Unreal 5.9 editor Python (ToolMenus, ScopedSlowTask, EditorDialog), Python `ctypes`/`subprocess`, PowerShell 5.1, `nvidia-smi`.

**Spec:** `docs/superpowers/specs/2026-12-17-unreal-plugin-design.md`

## Global Constraints

- Windows, Unreal 5.9, NVIDIA GPU 6 GB+. No C++ module; no Python, torch or models inside the plugin.
- `.uplugin` dependencies: PythonScriptPlugin, EditorScriptingUtilities, MetaHuman, MetaHumanCharacter, MetaHumanBodyTracker, CaptureManagerEditor, MediaPlate. ModelContextProtocol and the toolsets stay only in `ClappeReal.uproject`.
- Settings file `<project>/Saved/Config/ClappeReal.json`: `{"folder": <ClappeReal checkout>, "mode": "auto" | "keep_open" | "restart"}`; default folder `<plugin>/../../../..` when it holds `scene/pyproject.toml` and `scripts/run-scene.ps1`.
- Python `<folder>/scene/.venv/Scripts/python.exe`; scripts `<folder>/scripts/run-*.ps1`; setup `uv sync --project <folder>/scene --locked`.
- Restart editor: ask to save first, stop if cancelled; always start the user's editor again, with `{"error": ...}` in `request.json` when stage 1 failed; `PackageRestoreData.json` deleted only without `-KeepOpen`.
- Without `-KeepOpen` and `-Project`, every `run-*.ps1` behaves exactly as today. Generated content stays under `/Game/ClappeReal`. Film clips never committed.
- Unit tests: `"C:/Users/Alkan/Epic Games/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe" -m unittest discover -s unreal/ClappeReal/Plugins/ClappeReal/Content/Python/tests` (path after Task 2).

## Review Focus

1. A video path with spaces, brackets or non-ASCII letters (`C:\My Clips\take[1] ç.mp4`) must reach stage 1 and the script as one argument → `test_stage1_command_keeps_the_path_whole`, `test_restart_command_keeps_the_path_whole` (Task 3).
2. The plugin copied into another project, so the default folder doesn't exist → a message naming the *ClappeReal folder* setting, no traceback → `test_default_folder_none_outside_the_repo`, `test_check_folder_names_the_missing_part` (Task 3).
3. `nvidia-smi` missing, failing, or listing two GPUs → restart mode with a reason, or the first GPU's free memory → `test_free_memory_first_gpu`, `test_free_memory_unreadable`, `test_unknown_free_memory_restarts` (Task 1).
4. A hand-edited or corrupt `ClappeReal.json` → defaults, and the run goes on → `test_corrupt_settings_fall_back_to_defaults`, `test_unknown_mode_falls_back_to_auto` (Task 3).
5. Cancelling the file dialog, the save prompt or the progress dialog → nothing runs and nothing is left half-done; a second run while one is going is refused → hand checks in Task 5 step 4.

---

### Task 1: Measure stage 1 with the editor open; the mode choice

**Files:**
- Create: `unreal/ClappeReal/Content/Python/clappereal/run_modes.py`
- Test: `unreal/ClappeReal/Content/Python/tests/test_run_modes.py`
- Modify: `docs/performance.md`

**Interfaces:**
- Produces: `STAGE1_PEAK_MIB: int`, `MARGIN_MIB = 512`, `free_memory_mib(nvidia_smi_csv: str) -> int | None`, `choose_mode(setting: str, free_mib: int | None, peak_mib: int = STAGE1_PEAK_MIB, margin_mib: int = MARGIN_MIB) -> tuple[str, str]` returning `("keep_open" | "restart", reason)`.

- [ ] **Step 1: Measure.** Open the sample project in the editor (idle, level loaded). In a console, sample `nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader,nounits -lms 500` to a file while running `scene\.venv\Scripts\python -m clappereal_scene.combined local\seraph_test.mp4 <scratch out>` (it refuses nothing; only the scripts check for the editor). Record: editor idle used, peak used during stage 1, whether stage 1 finished or ran out of memory. Close the editor you opened, by PID.
- [ ] **Step 2: Write the failing tests** in `test_run_modes.py`:

```python
def test_free_memory_first_gpu(self):
    self.assertEqual(free_memory_mib("5120, 1024\n300, 7800\n"), 1024)
def test_free_memory_unreadable(self):
    for text in ("", "N/A, N/A", "nvidia-smi has failed"):
        self.assertIsNone(free_memory_mib(text))
def test_keep_open_when_it_fits(self):
    self.assertEqual(choose_mode("auto", 4000, peak_mib=3000, margin_mib=512)[0], "keep_open")
def test_restart_when_it_does_not_fit(self):
    mode, reason = choose_mode("auto", 3200, peak_mib=3000, margin_mib=512)
    self.assertEqual(mode, "restart"); self.assertIn("3200", reason)
def test_unknown_free_memory_restarts(self):
    self.assertEqual(choose_mode("auto", None)[0], "restart")
def test_setting_overrides_auto(self):
    self.assertEqual(choose_mode("keep_open", 10)[0], "keep_open")
    self.assertEqual(choose_mode("restart", 99999)[0], "restart")
```

- [ ] **Step 3: Run them.** Expected: ERROR, no module `clappereal.run_modes`.
- [ ] **Step 4: Implement `run_modes.py`.** `STAGE1_PEAK_MIB` = the measured peak minus the editor's idle use, rounded up to 100 MiB. If stage 1 ran out of memory in Step 1, set it above the card's total and say so in a comment, so Auto restarts on this machine. The CSV columns are `memory.used, memory.free`; free is the second number of the first line.
- [ ] **Step 5: Run the suite.** Expected: OK.
- [ ] **Step 6: Add the measurement** to `docs/performance.md` under a new "Stage 1 with the editor open" heading: one row (machine, editor idle, stage 1 peak, finished or not), one line on what Auto does on this machine.
- [ ] **Step 7: Commit** `"Measure stage 1 beside the editor and choose the run mode"`.

### Task 2: Move the Unreal Python into a plugin

**Files:**
- Create: `unreal/ClappeReal/Plugins/ClappeReal/ClappeReal.uplugin`
- Move (`git mv`): `unreal/ClappeReal/Content/Python/{clappereal,init_unreal.py,clappereal_sequence3.py,tests}` → `unreal/ClappeReal/Plugins/ClappeReal/Content/Python/`
- Modify: `unreal/ClappeReal/ClappeReal.uproject`, `README.md`, `README.tr.md`, `docs/*.md` and `scripts/*.ps1` wherever they name the old Python path, `.gitignore` if it lists it.

**Interfaces:**
- Produces: the plugin at `unreal/ClappeReal/Plugins/ClappeReal`; test path in Global Constraints.

- [ ] **Step 1: Write the `.uplugin`.** `FileVersion` 3, `FriendlyName` "ClappeReal", `Description` = the uproject's description, `Category` "Editor", `CanContainContent` true, `IsBetaVersion` true, `Installed` false, no `Modules`, `Plugins` = the seven in Global Constraints, each `Enabled: true`.
- [ ] **Step 2: Move** the Python with `git mv`; add `{ "Name": "ClappeReal", "Enabled": true }` to the uproject; remove the seven plugins the `.uplugin` now brings only if Unreal still enables them through it (keep them otherwise; check in Step 4).
- [ ] **Step 3: Update every reference** to `unreal/ClappeReal/Content/Python` (grep the repo) to the plugin path.
- [ ] **Step 4: Verify in the editor.** Run the suite from the new path (Expected: OK, same count as before). Open the sample project: the log shows the plugin's `init_unreal.py` ran (no request: nothing else happens) and `import clappereal` works in the Python console. Then run `.\scripts\run-sequence1.ps1 -Video local\seraph_test.mp4` unattended. Expected: exit 0, level built, as before the move.
- [ ] **Step 5: Commit** `"Move the Unreal Python into the ClappeReal plugin"`.

### Task 3: Settings and jobs (pure logic)

**Files:**
- Create: `.../clappereal/plugin_settings.py`, `.../clappereal/jobs.py`
- Test: `.../tests/test_plugin_settings.py`, `.../tests/test_jobs.py`

**Interfaces:**
- Consumes: `naming.VIDEO_EXTENSIONS`.
- Produces:
  - `plugin_settings`: `MODES = ("auto", "keep_open", "restart")`; `Settings(folder: str | None, mode: str)` dataclass; `load(path: str, plugin_dir: str) -> Settings`; `save(path: str, s: Settings) -> None`; `default_folder(plugin_dir: str) -> str | None`; `check_folder(folder: str | None) -> str | None` (error text or None); `python_exe(folder) -> str`; `script(folder, kind) -> str`.
  - `jobs`: `KINDS = ("scene", "room", "character", "animation")` (menu: Whole scene, Room, Character, Animation); `stem(video: str) -> str` (same rule as the scripts: non-alphanumeric runs → `_`, trimmed, else `"video"`); `out_dir(saved_dir, video, kind, time) -> str` (suffix `_combined`, `_scene`, `_character`; none for animation); `stage1_command(kind, python, video, out_dir, frames=12) -> list[str] | None` (modules `clappereal_scene.combined`, `clappereal_scene`, `clappereal_scene.character`; None for animation); `request_for(kind, video, out_dir, time, keep_open) -> dict` (the exact keys each script writes today, plus `keep_open`); `restart_command(script_path, video, project) -> list[str]` (`powershell -NoProfile -ExecutionPolicy Bypass -File <script> -Video <video> -Project <project> -KeepOpen`); `cover_command(python, video, frame, unreal_png, out_jpg) -> list[str]`; `summary_text(result: dict) -> str`; `file_filter() -> str` (comdlg32 filter: `"Video (*.avi;*.mkv;*.mov;*.mp4)\0*.avi;*.mkv;*.mov;*.mp4\0\0"`, extensions sorted from `VIDEO_EXTENSIONS`).

- [ ] **Step 1: Write the failing tests.** In `test_plugin_settings.py`: `test_round_trip` (save then load gives the same Settings); `test_missing_file_gives_defaults` (mode `"auto"`, folder = `default_folder(plugin_dir)`); `test_corrupt_settings_fall_back_to_defaults` (file text `"{not json"`); `test_unknown_mode_falls_back_to_auto` (`{"mode": "fast"}`); `test_default_folder_in_the_repo` (a temp tree `<root>/scene/pyproject.toml`, `<root>/scripts/run-scene.ps1`, plugin dir `<root>/unreal/P/Plugins/ClappeReal` → `<root>`); `test_default_folder_none_outside_the_repo`; `test_check_folder_names_the_missing_part` (no venv → text contains `"Set up stage 1"`; folder None → contains `"ClappeReal folder"`; no scripts → contains `"scripts"`).
  In `test_jobs.py`: `test_stem_matches_the_scripts` (`"take[1] ç.mp4"` → `"take_1"`; `"---.mp4"` → `"video"`); `test_out_dirs` (`scene` → `<saved>/clip_20261217_101010_combined`); `test_stage1_command_keeps_the_path_whole` (video `C:/My Clips/take[1] ç.mp4` is exactly one list item; `--frames`, `"12"` at the end); `test_animation_has_no_stage1`; `test_requests_match_the_scripts` (scene: `{"video","combined","time","keep_open"}`; room: `{"video","scene","result","time","keep_open"}`; character: `{"video","character","result","time","keep_open"}`; paths with forward slashes); `test_restart_command_keeps_the_path_whole`; `test_cover_command`; `test_summary_text` (a combined `last_run.json`-like dict with measurements, two warnings, `placed.found` True frame 3, timings, `cover_unreal` → text holds `"frame 3"`, both warnings and the total seconds; a failed result → the error text only); `test_file_filter`.
- [ ] **Step 2: Run them.** Expected: ERROR, modules missing.
- [ ] **Step 3: Implement** both modules. `load` never raises: any read or parse error gives defaults.
- [ ] **Step 4: Run the suite.** Expected: OK.
- [ ] **Step 5: Commit** `"Plugin settings and jobs"`.

### Task 4: The restart path: scripts and editor start-up

**Files:**
- Modify: `scripts/run-scene.ps1`, `scripts/run-sequence1.ps1`, `scripts/run-sequence2.ps1`, `scripts/run-sequence3.ps1`
- Modify: `.../Content/Python/init_unreal.py`, `.../clappereal/pipeline.py` (`_report`)
- Create: `.../clappereal/plugin_finish.py`

**Interfaces:**
- Consumes: `jobs.summary_text`, `jobs.cover_command`, `plugin_settings.load`, `plugin_settings.python_exe`.
- Produces: `plugin_finish.finish(result: dict) -> None`: called by `pipeline._report` when the run is not quitting. It composes `cover.jpg` (combined runs with `cover_unreal`, next to it, 60 s limit, a warning if it fails), loads `result["level"]` when present, and shows `summary_text` in the Output Log and in `unreal.EditorDialog.show_message`.

- [ ] **Step 1: Scripts.** Each gains `[string]$Project` (default: the sample uproject, resolved in the body like `$Python`) and `[switch]$KeepOpen`. With `-KeepOpen`:
  - wait up to 120 s for running `UnrealEditor` processes to exit instead of refusing;
  - leave `PackageRestoreData.json` alone;
  - on a stage 1 failure, write `@{ error = <message>; keep_open = $true }` to `request.json`;
  - write `keep_open = $true` into the normal request;
  - start the editor on `$Project` without `-Wait`, and skip the summary and cover lines (the editor does them).
  Without the switches the code paths are unchanged. Keep UTF-8 BOM and CRLF; parse-check each with `[Parser]::ParseFile`.
- [ ] **Step 2: `init_unreal.py`.** An `error` request shows the error in `EditorDialog.show_message` and builds nothing. Otherwise `quit_when_done = not request.get("keep_open")` is passed to every `run_request` / `pipeline.run`.
- [ ] **Step 3: `pipeline._report`.** After writing the result, call `plugin_finish.finish(result)` when `quit_when_done` is False, inside a try that logs and never raises. The scripts' unattended runs still quit as before.
- [ ] **Step 4: Verify.** Suite: Expected OK. Unattended `.\scripts\run-sequence1.ps1 -Video local\seraph_test.mp4`: exit 0, editor closes, same as before. Restart path by hand: open the sample project, run `.\scripts\run-sequence1.ps1 -Video local\seraph_test.mp4 -KeepOpen` from a console, close the editor. Expected: stage 1 runs, the editor reopens with `MAP_seraph_test_scene` loaded and the summary dialog. Same with a missing video file. Expected: the editor reopens and shows the error.
- [ ] **Step 5: Commit** `"Restart path: scripts reopen the user's editor"`.

### Task 5: The menu and the keep-open path

**Files:**
- Create: `.../clappereal/plugin_menu.py`, `.../clappereal/plugin_run.py`
- Modify: `.../Content/Python/init_unreal.py` (register the menu on start-up)

**Interfaces:**
- Consumes: everything above.
- Produces: `plugin_menu.register() -> None`; `plugin_run.start(kind: str) -> None`, `plugin_run.setup_stage1() -> None`, `plugin_run.open_settings() -> None`.

- [ ] **Step 1: `plugin_menu.register()`** adds a "ClappeReal" section to `LevelEditor.MainMenu.Tools` with six entries: *Whole scene from video…*, *Room from video…*, *Character from video…*, *Animation from video…*, *Set up stage 1…*, *Settings…*. Each runs a Python command calling `plugin_run`. Call it from `init_unreal.py` on every start-up.
- [ ] **Step 2: `plugin_run.start(kind)`:**
  1. Refuse if a run is going (module flag).
  2. Load the settings; for kinds with a stage 1, `check_folder` → dialog and stop on an error.
  3. Pick the video with `comdlg32.GetOpenFileNameW` and `jobs.file_filter()`; stop on cancel.
  4. Animation: `pipeline.run(video, DEFAULT_TARGET, False)`.
  5. Otherwise read free memory with `nvidia-smi` (5 s timeout; any failure → None); `choose_mode`; log the reason.
  6. **keep_open:** `Popen(stage1_command, creationflags=CREATE_NO_WINDOW)`, stdout and stderr to `<out_dir>/stage1.log`. Poll in a `ScopedSlowTask` showing elapsed time, with Cancel, which kills the process tree (`taskkill /T /F /PID`). When it exits: non-zero → a dialog with the last lines of `stage1.log`; zero → `run_request(request_for(..., keep_open=True), False)`.
  7. **restart:** `EditorLoadingAndSavingUtils.save_dirty_packages_with_dialog(True, True)`; on False stop. Then `Popen(restart_command(...), creationflags=CREATE_NEW_CONSOLE)` and `SystemLibrary.quit_editor()`.
- [ ] **Step 3: `setup_stage1()`** checks `shutil.which("uv")`. If missing, a dialog with `https://docs.astral.sh/uv/getting-started/installation/`. Otherwise run `uv sync --project <folder>/scene --locked` in a new console window. **`open_settings()`** writes the file if missing, shows the current values and the path in a dialog, and opens it with `os.startfile`.
- [ ] **Step 4: Verify by hand** in the sample project:
  1. The menu shows six entries.
  2. Cancelling the file dialog does nothing.
  3. With `mode: keep_open`, Whole scene on `local/seraph_test.mp4`: progress dialog, then the level opens with the character, the summary dialog and `cover.jpg`.
  4. Cancel during stage 1: the process is gone (`tasklist`), and no request or level is left.
  5. Starting a second run while one is going is refused.
  6. With `mode: restart`, the save prompt appears; cancelling it stops; accepting it restarts and the level opens.
  7. Animation from video runs in the open editor.
  Record each in the ledger.
- [ ] **Step 5: Commit** `"Tools ▸ ClappeReal menu with both run modes"`.

### Task 6: Install docs

**Files:**
- Modify: `README.md`, `README.tr.md`

- [ ] **Step 1:** Add "Install as a plugin" (EN) / "Eklenti olarak kurulum" (TR) before "How to run":
  1. Clone the repo.
  2. Copy `unreal/ClappeReal/Plugins/ClappeReal` into `<your project>/Plugins/`.
  3. Enable it (it brings MetaHuman Body Tracker, which must be installed from Fab).
  4. Run Tools ▸ ClappeReal ▸ *Set up stage 1…*.
  5. If the project is not the sample, set *ClappeReal folder* in *Settings…*.
  Then a short note on the three modes and what Auto picks on a 6 GB card (from Task 1). Mention that the scripts still work for unattended runs.
- [ ] **Step 2:** Both suites green (`scene` and the plugin path); commit `"Document installing the plugin"`.
