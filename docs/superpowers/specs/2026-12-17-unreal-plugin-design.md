# ClappeReal as an Unreal plugin — design

## Intent

Today ClappeReal is a sample Unreal project plus PowerShell scripts: you clone the repo, close the editor and run
`run-scene.ps1`, which opens and closes the editor by itself. The user wants it to be an installable Unreal plugin, so
a game developer can drop it into their own project and run it from the editor's menus. The first audience is
technical users on GitHub, who don't mind running one setup command. Fab comes later, once this version holds up.

## Goals

- A plugin folder `ClappeReal/` that a user copies into `<their project>/Plugins/` and enables. It holds the
  `.uplugin` and all the Unreal Python (`clappereal/`, `init_unreal.py`, `clappereal_sequence3.py`).
- **Tools ▸ ClappeReal** menu in the level editor with:
  - *Whole scene from video…* (today's `run-scene.ps1`)
  - *Room from video…* (`run-sequence1.ps1`)
  - *Character from video…* (`run-sequence2.ps1`)
  - *Animation from video…* (`run-sequence3.ps1`; no stage 1)
  - *Set up stage 1…*
  - *Settings…*
- Each video entry opens a Windows file dialog (mp4, mov, avi, mkv, webm, as `naming.validate_video` allows), then runs
  the same two stages as the script and opens the finished level in the editor.
- Two ways to run stage 1, chosen by a setting **Stage 1 mode**:
  - **Keep editor open**: stage 1 runs as a child process of the editor, with a progress dialog that can be cancelled.
    Then stage 2 runs in the open editor as today, with `quit_when_done=False`, and the finished level is loaded.
  - **Restart editor**: the user is asked to save, the editor closes, the matching `run-*.ps1` runs stage 1 with the
    whole GPU, starts the editor on the user's project, stage 2 builds the level, and the editor stays open with it.
  - **Auto** (default): Keep editor open if the GPU's free memory, measured just before the run, is at least the
    stage 1 peak plus a margin; Restart editor otherwise. The log says which one was used and why.
- The sample project `unreal/ClappeReal` uses the plugin (moved to `unreal/ClappeReal/Plugins/ClappeReal/`), so there is
  one copy of the code. The `run-*.ps1` scripts keep working exactly as today for unattended runs.
- README (EN + TR) gets an "Install as a plugin" section.

## Non-goals

- Fab listing, packaging or review; Mac or Linux; a C++ module.
- Shipping Python, torch or the models inside the plugin. Stage 1 keeps its own venv (`scene/`, set up with uv).
- New features in the pipelines themselves; Unity and Blender.

## Anti-goals

- A run that leaves the user's open, unsaved work lost: Restart editor must offer to save first and stop if they cancel.
- An editor that looks frozen with no way out: Keep editor open shows progress and Cancel, and Cancel kills stage 1.
- Breaking the existing scripts or the sample project's flow.

## Constraints

- Windows, Unreal 5.9, NVIDIA GPU with 6 GB+ (as today). The MetaHuman Body Tracker plugin stays a required
  dependency; the `.uplugin` lists PythonScriptPlugin, EditorScriptingUtilities, MetaHuman, MetaHumanCharacter,
  MetaHumanBodyTracker, CaptureManagerEditor and MediaPlate. The MCP toolset plugins stay only in the sample
  `.uproject` (development use).
- Unreal's Python has no file dialog: use the Windows common dialog through `ctypes` (`comdlg32.GetOpenFileNameW`).
- A setting **ClappeReal folder**: the user's checkout of this repo, which holds `scene/` (stage 1 and its venv) and
  `scripts/`. Default: found from the plugin's place in the repo layout (`<plugin>/../../../..`); a user who copied the
  plugin into their own project sets it once. Python is `<folder>/scene/.venv/Scripts/python.exe`, the scripts are
  `<folder>/scripts/run-*.ps1`. *(My call, from the builder check: one setting instead of separate scene and script
  paths, since technical users clone the repo anyway.)*
- *Set up stage 1…* runs `uv sync --project <folder>/scene --locked` in a visible console window (needs uv; if uv is
  missing it says so and links the uv install page). Models still download on the first run, as today.
- Settings live in the user's project: `Saved/Config/ClappeReal.json` (ClappeReal folder, stage 1 mode). Settings… opens a
  small dialog or the JSON file; plain is fine.
- Copyrighted clips never go into the repo; generated content stays under `/Game/ClappeReal` in the user's project.

## Approaches considered

- **A. Keep editor open only.** Cleanest to use, but only works if the editor and stage 1 fit on the GPU together;
  unknown on 6 GB.
- **B. Restart editor only.** Today's proven path, works on any supported GPU, but closes the editor for ~10 minutes.
- **C. Both, chosen by a setting with an Auto default (chosen).** The user picked C: it gives the clean flow where the
  GPU allows and stays safe where it doesn't, at the cost of building and testing both paths.

## What is decided

- Auto's threshold comes from measuring stage 1's peak GPU memory on the Seraph test clip with the editor open
  (`nvidia-smi` sampling), done as the first step of the work. Free memory is read with `nvidia-smi` too.
- Restart editor reuses the scripts. They gain `-Project <uproject>` (default: the sample project, as today) and
  `-KeepOpen`, which waits for the running editor to exit instead of refusing, writes `keep_open: true` into
  `request.json`, and does not wait for the editor afterwards. `init_unreal.py` then passes `quit_when_done=False` and
  loads the finished level.
- Keep editor open runs stage 1 with the same command line the script uses, polls it on the Slate tick, and feeds its
  printed progress into the dialog. It then calls the same `run_request` functions `init_unreal.py` calls today.
- The whole scene's cover and the run summary stay in plugin runs, in both modes *(my call)*: after stage 2 the editor
  runs `clappereal_scene.cover` with the venv Python as a second child process, writes `cover.jpg` next to stage 1's
  files, and shows the summary the script prints today (measurements, warnings, placement, timings, cover path) in the
  Output Log and in a message dialog at the end. With `-KeepOpen` the script leaves the cover to the editor.
- Restart editor failures *(my call)*: the script always starts the user's editor again. If stage 1 failed or the
  console was closed, it writes `request.json` with `{"error": ...}`, and `init_unreal.py` shows that error in a dialog
  instead of building. No path leaves the user without their editor.
- Crash-recovery data *(my call)*: `Saved/Autosaves/PackageRestoreData.json` is deleted only for unattended runs (no
  `-KeepOpen`), as today; a user's own recovery data is never touched.
- Pure logic (mode choice, threshold, paths, request building, the file-dialog filter) goes in modules without
  `import unreal` and gets unit tests in the existing Unreal test suite. Menus, dialogs and the restart are checked by
  hand in the editor.

## Left to the builder

- Menu wording and icons; whether Settings… is a dialog or opens the JSON.
- How progress lines from stage 1 are parsed (any stable printed marker is fine).
- The margin above the measured peak (start around 0.5 GB).
