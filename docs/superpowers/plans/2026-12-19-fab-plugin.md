# ClappeReal on Fab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A free, self-contained Fab code plugin for UE 5.9: a C++ editor module, the existing Python menu, and a
bundled stage-1 kit that *Set up stage 1* installs into local app data, plus the build script, the upload zip and the
listing text.

**Architecture:** The plugin keeps its Python menu. A tiny C++ module makes it a Fab code plugin. Stage 1's source and
scripts are copied into `Content/Stage1/` at build time; setup copies that kit to
`%LOCALAPPDATA%\ClappeReal\stage1-<version>` and runs `uv sync` there, and that folder becomes "the ClappeReal folder"
when no clone is configured or found.

**Tech Stack:** UE 5.9 (C++ editor module, Python plugin), PowerShell, RunUAT BuildPlugin, Python unittest.

**Spec:** `docs/superpowers/specs/2026-12-19-fab-plugin-design.md`

## Global Constraints

- UE 5.9 only, Win64 only; `.uplugin` `EngineVersion` "5.9.0", `SupportedTargetPlatforms` ["Win64"], version 1.0.0.
- Fab layout: `ClappeReal.uplugin`, `Config/`, `Content/`, `Resources/`, `Source/ClappeRealEditor/{Public,Private,ClappeRealEditor.Build.cs}`.
- No model weights, no `.venv`, no `vendor/`, no `__pycache__`, no `tests/`, no film frames inside the plugin or zip.
- Folder order: the Settings value, else the clone next to the plugin (`default_folder`), else the installed kit.
- Nothing is ever written inside the plugin folder at run time (it may be under a read-only engine folder).
- The Unreal path runs stage 1 without `--motion` (no SAM 3D Body); setup is `uv sync --project <folder>/scene --locked`
  (needs uv and git: MapAnything is a git dependency).
- Plugin Python tests: `python -m unittest discover -s unreal/ClappeReal/Plugins/ClappeReal/Content/Python/tests`
  (repo root; no Unreal needed). Stage 1 suite: `cd scene && uv run --locked --with pytest pytest -q`.
- Engine root: `$env:UE_5_9_ROOT`, else `~/Epic Games/UE_5.9` (as the scripts do).
- Never commit `unreal/ClappeReal/Config/DefaultEngine.ini`; commit by path. `dist/` is gitignored.

## Review Focus

1. Plugin installed under a read-only engine folder: setup writes only to local app data —
   Task 1 `test_install_kit_writes_outside_the_plugin`.
2. A developer clone next to the plugin, or a folder in Settings, still wins over an installed kit —
   Task 1 `test_resolve_prefers_setting_then_clone_then_kit`.
3. Setting up again over an existing kit keeps its `.venv` (no multi-GB re-download) and refreshes the code —
   Task 1 `test_install_kit_keeps_venv_and_refreshes_code`.
4. A Windows user name with spaces and non-ASCII (`C:\Users\Ali Çelik\AppData\Local`) — Task 1
   `test_kit_dir_handles_spaces_and_non_ascii`.
5. Python Editor Script Plugin disabled: a clear log line says what to enable — Task 2 Step 4 (log check).

---

### Task 1: The installed stage-1 kit as the default folder

**Files:**
- Modify: `unreal/ClappeReal/Plugins/ClappeReal/Content/Python/clappereal/plugin_settings.py`,
  `.../clappereal/plugin_run.py` (`setup_stage1`, `open_settings`), `.../clappereal/plugin_finish.py` (where
  `current_settings()` calls `plugin_settings.load`)
- Test: `.../Content/Python/tests/test_plugin_settings.py`

**Interfaces:**
- Produces (plugin_settings, no `unreal` import):
  - `KIT_SUBDIR = os.path.join("Content", "Stage1")`
  - `plugin_version(plugin_dir: str) -> str` — `VersionName` from `ClappeReal.uplugin`, "dev" if unreadable.
  - `kit_source(plugin_dir: str) -> str | None` — `<plugin>/Content/Stage1` if it holds `scene/pyproject.toml`.
  - `kit_dir(local_appdata: str, version: str) -> str` — `<local_appdata>/ClappeReal/stage1-<version>`.
  - `install_kit(source: str, dest: str) -> None` — copy `scene/` and `scripts/` from source to dest, replacing code
    files but never deleting `dest/scene/.venv` or `dest/scene/vendor`.
  - `load(path, plugin_dir, local_appdata=None) -> Settings` — folder = setting, else `default_folder(plugin_dir)`, else
    `kit_dir(...)` if it holds `scripts/run-scene.ps1`, else the kit dir anyway when the plugin carries a kit (so setup
    knows where to install), else None.
  - `check_folder` message without a folder: "Run Tools > ClappeReal > Set up stage 1, or set your ClappeReal clone in
    Tools > ClappeReal > Settings."
- Consumes: nothing new.

- [ ] **Step 1: Write the failing tests** in `test_plugin_settings.py`:
  - `test_plugin_version_reads_uplugin` — a temp `ClappeReal.uplugin` with `"VersionName": "1.0.0"` → "1.0.0"; missing → "dev".
  - `test_kit_dir_handles_spaces_and_non_ascii` — `kit_dir(r"C:\Users\Ali Çelik\AppData\Local", "1.0.0")` ==
    `os.path.join(r"C:\Users\Ali Çelik\AppData\Local", "ClappeReal", "stage1-1.0.0")`.
  - `test_install_kit_writes_outside_the_plugin` — source kit inside a temp plugin dir made read-only-by-convention
    (record its file list); after `install_kit(source, dest)` the plugin's file list is unchanged and
    `dest/scene/pyproject.toml`, `dest/scripts/run-scene.ps1` exist.
  - `test_install_kit_keeps_venv_and_refreshes_code` — dest already has `scene/.venv/marker` and an old
    `scene/clappereal_scene/x.py` with "old"; source has "new" → marker still there, x.py reads "new".
  - `test_resolve_prefers_setting_then_clone_then_kit` — with all three present: setting wins; without the setting:
    the clone; without the clone: the installed kit; with an uninstalled kit in the plugin: the kit dir (not None).
  - `test_no_folder_message_names_setup_first` — `check_folder(None)` starts with "Run Tools > ClappeReal > Set up stage 1".
- [ ] **Step 2: Run** the plugin tests. Expected: the new tests fail (`AttributeError`/assertion), the old ones pass.
- [ ] **Step 3: Implement** the Interfaces above in `plugin_settings.py`; `plugin_finish.current_settings()` passes
  `os.environ.get("LOCALAPPDATA")`. `plugin_run.setup_stage1()`: when the folder is the kit dir and
  `kit_source(plugin_dir)` exists, `install_kit` first, then the same `uv sync` command; message names the folder.
  `open_settings()` says which kind the folder is ("your clone" / "the installed stage 1").
- [ ] **Step 4: Run** the plugin tests. Expected: all pass (old count + 6).
- [ ] **Step 5: Commit** — "Plugin: install stage 1 from the plugin's own kit".

### Task 2: C++ module, manifest and icon

**Files:**
- Create: `.../Plugins/ClappeReal/Source/ClappeRealEditor/ClappeRealEditor.Build.cs`,
  `.../Source/ClappeRealEditor/Public/ClappeRealEditorModule.h`,
  `.../Source/ClappeRealEditor/Private/ClappeRealEditorModule.cpp`, `.../Resources/Icon128.png`,
  `.../Config/FilterPlugin.ini`
- Modify: `.../ClappeReal.uplugin`

**Interfaces:**
- Produces: module `ClappeRealEditor` (Type "Editor", LoadingPhase "Default", PlatformAllowList ["Win64"]); log category
  `LogClappeReal`.

- [ ] **Step 1:** `.uplugin`: Version 2, VersionName "1.0.0", EngineVersion "5.9.0", SupportedTargetPlatforms
  ["Win64"], CreatedBy "alkank", CreatedByURL / DocsURL / SupportURL the GitHub repo (SupportURL = its issues page),
  `Modules` with the module above, `IsBetaVersion` true until Task 4 passes, keep the plugin dependencies.
- [ ] **Step 2:** Module: `StartupModule` checks `FModuleManager::Get().IsModuleLoaded("PythonScriptPlugin")` (after
  the module manager is ready); if not, `UE_LOG(LogClappeReal, Error, ...)` with "ClappeReal needs the Python Editor
  Script Plugin: enable it in Edit > Plugins and restart." `Build.cs` depends on Core, CoreUObject, Engine, Projects.
  `FilterPlugin.ini` lists `/Content/Stage1/...` so packaging keeps the kit. Icon: a plain 128×128 PNG.
- [ ] **Step 3: Verify the Fab build:**
  `& "$env:UE_5_9_ROOT\Engine\Build\BatchFiles\RunUAT.bat" BuildPlugin -Plugin="<repo>\unreal\ClappeReal\Plugins\ClappeReal\ClappeReal.uplugin" -Package="<repo>\dist\build-check" -TargetPlatforms=Win64 -Rocket`
  Expected: "BUILD SUCCESSFUL"; `dist\build-check\Binaries\Win64\UnrealEditor-ClappeRealEditor.dll` exists.
- [ ] **Step 4: Verify the sample project still loads it:** open `unreal/ClappeReal` headless with
  `-ExecutePythonScript` printing `unreal.ToolMenus` has the ClappeReal menu; log has no `LogClappeReal: Error`. Then
  the same with PythonScriptPlugin disabled in a throwaway copy of the `.uproject`: the error line appears.
- [ ] **Step 5: Commit** — "Plugin: C++ editor module, Fab manifest and icon" (ignore `Binaries/`, `Intermediate/` of the plugin).

### Task 3: Build script and the upload zip

**Files:**
- Create: `scripts/build-fab-plugin.ps1`
- Modify: `.gitignore` (`dist/`)

**Interfaces:**
- Consumes: Task 1 `KIT_SUBDIR`, Task 2 manifest.
- Produces: `dist/fab/ClappeReal/` (source plugin + kit), `dist/fab-build/` (RunUAT output),
  `dist/ClappeReal-<VersionName>-fab.zip` (top folder `ClappeReal/`).

- [ ] **Step 1:** Script steps, failing loudly on any error: clean `dist/fab*`; copy the plugin without
  `Binaries/ Intermediate/ __pycache__/ Content/Python/tests/`; copy into `Content/Stage1/`: `scene/pyproject.toml`,
  `scene/uv.lock`, `scene/README.md`, `scene/clappereal_scene/` (no `__pycache__`), and `scripts/*.ps1` except
  `build-fab-plugin.ps1`; run the plugin unit tests from the repo; run RunUAT BuildPlugin on `dist/fab/ClappeReal`
  into `dist/fab-build`; zip `dist/fab/ClappeReal` (not the build) to the zip path; print the zip path and size.
- [ ] **Step 2: Run** `powershell -File scripts/build-fab-plugin.ps1`. Expected: exit 0, "BUILD SUCCESSFUL" in its log,
  the zip exists.
- [ ] **Step 3: Check the zip** with a short Python one-liner listing entries. Expected: contains
  `ClappeReal/ClappeReal.uplugin`, `ClappeReal/Source/ClappeRealEditor/ClappeRealEditor.Build.cs`,
  `ClappeReal/Content/Python/clappereal/plugin_menu.py`, `ClappeReal/Content/Stage1/scene/uv.lock`,
  `ClappeReal/Content/Stage1/scripts/run-scene.ps1`, `ClappeReal/Resources/Icon128.png`, `ClappeReal/Config/FilterPlugin.ini`;
  and no entry containing `.venv`, `vendor`, `__pycache__`, `Binaries`, `Intermediate`, `tests`, `.mp4`, `.jpg`.
- [ ] **Step 4: Commit** — "Build script for the Fab upload zip".

### Task 4: Fresh-project check, listing text and docs

**Files:**
- Create: `docs/fab-listing.md`
- Modify: `README.md`, `README.tr.md` ("Install from Fab" under "Install as a plugin"), `.uplugin` (`IsBetaVersion`
  false after the check), `docs/performance.md` (one row)

- [ ] **Step 1: Fresh project:** a new empty UE 5.9 project in `local/fab-check/` (copy of a blank `.uproject` with
  MetaHuman plugins enabled), `dist/fab-build` copied to its `Plugins/ClappeReal`, a throwaway
  `LOCALAPPDATA`-like folder is NOT used: the real `%LOCALAPPDATA%\ClappeReal\stage1-1.0.0` is (tell the user its path).
  Open headless with a Python check: settings folder resolves to the kit dir. Run setup's two steps
  (`install_kit` + `uv sync --project <kit>\scene --locked`) from the same code path, then
  `<kit>\scripts\run-scene.ps1 -Video "local\seraph [take 1] ğ.mp4" -Project <fresh .uproject>`.
  Expected: stage 1 finishes, the level is built in the fresh project, `cover.jpg` exists; compare it to
  `local/showcase/combined-seraph-cover.jpg` by eye; save it to `local/showcase/fab_check_seraph_cover.jpg`.
- [ ] **Step 2:** `docs/fab-listing.md`: title "ClappeReal: film clip to editable scene"; a 200-character short
  description; long description (what you get, how it works, limits from README); technical details (UE 5.9, Win64,
  NVIDIA GPU 6 GB+, 16 GB RAM, uv and git, about 10 GB of downloads at setup, MetaHuman plugins); third-party
  declaration: MapAnything (Apache-2.0), SAM 2.1 (Apache-2.0), Grounding DINO (Apache-2.0), ViTPose (Apache-2.0),
  PyTorch (BSD-3), Open3D (MIT), OpenCV (Apache-2.0), all downloaded at setup, none bundled; links: GitHub, docs,
  issues; screenshot list from the engine only. README/README.tr: install from Fab, then Set up stage 1.
- [ ] **Step 3:** `IsBetaVersion` false; rebuild with the script; plugin tests and stage 1 suite pass.
- [ ] **Step 4: Commit** — "Fab listing text and docs; plugin 1.0.0".
