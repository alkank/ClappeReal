# Sequence 3 · Video to MetaHuman Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Status note (December 14, 2026):** Sequence 3 is implemented, but Tasks 3–5 changed during implementation. The Unreal calls turned out to be asynchronous, so instead of the synchronous `ingest_video` / `process_body` functions below, the code has a pure `checks.py` module (result checks, unit-tested) and a tick-driven runner in `pipeline.py`. The target is the plugin's standard body mesh `SKM_Body` instead of a project MetaHuman. `run-sequence3.ps1` starts the pipeline through `init_unreal.py` rather than `-ExecutePythonScript`. See [the API notes](../../api-notes.md).

**Goal:** One command produces body animation from a given video with Markerless Motion Capture, applies it to a MetaHuman and builds a Level Sequence that plays it side by side with the source video.

**Architecture:** A small Python package under `Content/Python/clappereal/` inside the Unreal 5.9 project. Steps live in separate modules: video ingest, processing and export, scene building. Pure logic (naming, argument checks) is independent of the `unreal` module and is unit-tested with the engine's embedded Python. Steps that touch Unreal are verified end to end with the test clip.

**Tech Stack:** Unreal Engine 5.9.0, the engine's embedded Python 3 (no separate system Python), MetaHuman Animator, MetaHuman Animator Markerless Motion Capture, Capture Manager / Live Link Hub, Sequencer.

**Spec:** `docs/superpowers/specs/2026-12-14-sequence3-video-to-metahuman-design.md`

## Global Constraints

- Unreal Engine 5.9.0, Windows, DirectX 12 (RHI default).
- Install location: `C:/Users/Alkan/Epic Games/UE_5.9`. Engine Python: `Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe`.
- Project: `unreal/ClappeRealV1/ClappeRealV1.uproject`. Python package: `unreal/ClappeRealV1/Content/Python/clappereal/`.
- Processing settings: Body Tracking on, Facial Tracking off, Head Movement Mode `Disable`. Export: *Existing Skeleton*, target MetaHuman.
- Test videos live under `local/` and stay out of git. Folders Unreal generates (`Binaries`, `DerivedDataCache`, `Intermediate`, `Saved`) stay out of git too.
- Paths are written with forward slashes (`/`) everywhere.

## Review Focus

1. **The video's fps is read as 0 or 29.97** → check fps after ingest. If 0, write the real fps by hand and log it clearly (Task 3 test).
2. **GPU memory (6 GB VRAM) runs out** → don't swallow the processing error. The command must end with a non-zero exit code and the message "GPU memory may be insufficient; shorten the clip or lower the resolution" (Task 4).
3. **The same video is processed twice** → asset names must not collide. Each run produces new timestamped names (Task 2 test).
4. **The video file is missing or has an unsupported extension** → the command stops quickly, before entering Unreal, with a clear error (Task 2 test).
5. **The person leaves the frame or the animation comes back empty** → if the exported animation has 0 frames, raise an error and don't build an empty scene (Task 4).

---

### Task 1: Project skeleton and API discovery

**Files:**
- Create: `unreal/ClappeRealV1/ClappeRealV1.uproject`, `unreal/ClappeRealV1/Config/DefaultEngine.ini`, `unreal/ClappeRealV1/Content/Python/discover_api.py`, `docs/api-notes.md`
- Modify: `.gitignore` (engine-generated folders such as `unreal/**/Content/__ExternalActors__`)

**Interfaces:**
- Produces: the command that runs Unreal in the background. All later tasks use it:
  `"<UE>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "<repo>/unreal/ClappeRealV1/ClappeRealV1.uproject" -run=pythonscript -script="<script> <args>" -unattended -nop4 -nosplash`
- Produces: `docs/api-notes.md`, the real class and function names. Tasks 3–5 use these names.

- [ ] **Step 1:** Write the `.uproject`. `EngineAssociation: "5.9"`. Enabled plugins: `PythonScriptPlugin`, `EditorScriptingUtilities`, `MetaHumanAnimator`, `MetaHumanCharacter`, `CaptureManager` and the real name of the Markerless plugin. Real names are read from `<UE>/Engine/Plugins/**/*.uplugin` and `<UE>/Engine/Plugins/Marketplace/**/*.uplugin`; never guessed.
- [ ] **Step 2:** Write `discover_api.py`. It prints the classes in `dir(unreal)` whose names contain `Capture|Ingest|Performance|MetaHuman|Markerless|Body`, with their public methods. It also lists the `.py` and `ReadMe.txt` files in the plugins' `Content/Python` folders.
- [ ] **Step 3:** Run the script with the command above. Expected: exit code 0, at least one `MetaHumanPerformance` class in the output and the Markerless plugin's "loaded" line.
- [ ] **Step 4:** Write the ingest, process and export calls found, together with the sample scripts (`process_performance.py`, `export_performance.py`), to `docs/api-notes.md`.
- [ ] **Step 5:** Add a ready-made MetaHuman to the project: pick a preset in MetaHuman Creator, assemble it and save it under `/Game/MetaHumans/<Name>`. This step may need the editor UI. If so, do it together with the user and note the path in `docs/api-notes.md`.
- [ ] **Step 6:** Commit: `git add -- unreal/ClappeRealV1 docs/api-notes.md .gitignore && git commit -m "Add the Unreal 5.9 project skeleton and MetaHuman Animator API notes"`

### Task 2: Pure helpers (arguments and naming)

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/__init__.py`, `.../clappereal/naming.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_naming.py`

**Interfaces:**
- Produces: `validate_video(path: str) -> str`. Returns an absolute, normalized path; raises `ValueError` if the file is missing or the extension isn't `.mp4/.mov/.mkv/.avi`.
- Produces: `run_names(video_path: str, now: datetime) -> RunNames`. `RunNames` is a dataclass: `take`, `capture_data`, `performance`, `animation`, `sequence`. All are package paths under `/Game/ClappeReal/<stem>_<YYYYMMDD_HHMMSS>/` with `CD_`, `PERF_`, `A_`, `LS_` prefixes.

- [ ] **Step 1:** Write the tests:
  - `test_missing_file_raises` → a missing path raises `ValueError`.
  - `test_bad_extension_raises` → a `.txt` extension raises `ValueError`.
  - `test_names_are_timestamped` → `run_names("C:/v/arm step.mp4", datetime(2026,12,14,9,5,7)).animation == "/Game/ClappeReal/arm_step_20261214_090507/A_arm_step"`.
  - `test_two_runs_differ` → different `now` values give different `sequence` paths.
- [ ] **Step 2:** Run the tests: `"<UE>/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe" -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests`. Expected: FAIL because the module is missing.
- [ ] **Step 3:** Implement `naming.py`. Spaces and characters Unreal rejects in the file name are replaced with `_`.
- [ ] **Step 4:** Run the tests again. Expected: 4 tests PASS.
- [ ] **Step 5:** Commit: `git add -- unreal/ClappeRealV1/Content/Python && git commit -m "Add run naming and video validation"`

### Task 3: Video ingest (Capture Data)

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/ingest.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_ingest_fps.py`

**Interfaces:**
- Consumes: `RunNames` (Task 2) and the ingest API in `docs/api-notes.md` (Task 1).
- Produces: `ingest_video(video_path: str, names: RunNames) -> str`. Returns the package path of the Capture Data asset.
- Produces: `resolve_fps(reported: float, fallback: float) -> float`. Pure: if `reported` is 0 or negative, returns `fallback` and logs a warning.

- [ ] **Step 1:** Write the tests:
  - `resolve_fps(0, 60) == 60`
  - `resolve_fps(29.97, 60) == 29.97`
  - `resolve_fps(-1, 30) == 30`
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement `resolve_fps` and `ingest_video`. `ingest_video` uses the Capture Manager / Mono Video Ingest Python call found in Task 1 to ingest the video to `names.capture_data`, then fixes the fps with `resolve_fps`.
- [ ] **Step 4:** Run the pure tests. Expected: PASS. Then run a script that calls `ingest_video` on `local/test-clip.mp4`. Expected: a Capture Data asset appears in the content browser and its fps is above 0.
- [ ] **Step 5:** Commit.

### Task 4: Processing and export

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/process.py`

**Interfaces:**
- Consumes: the result of `ingest_video` (Task 3) and the MetaHuman path (Task 1, Step 5).
- Produces: `process_body(capture_data: str, metahuman: str, names: RunNames) -> str`. Returns the package path of the Animation Sequence asset.
- Produces: `ClappeRealError(Exception)`. Used for errors shown to the user.

- [ ] **Step 1:** Implement `process_body`. Steps:
  1. Create a MetaHuman Performance at `names.performance` with the settings from Global Constraints.
  2. Run processing and wait for it to finish.
  3. Export to the target MetaHuman with the *Existing Skeleton* option.
  - If processing fails, raise `ClappeRealError("Processing failed; GPU memory (6 GB) may be insufficient. Shorten the clip or lower the resolution.")` with the original error message appended.
  - If the animation has 0 frames, raise `ClappeRealError("Animation is empty: the person may not be visible in frame.")`.
- [ ] **Step 2:** Run it on the test clip. Expected: an Animation Sequence with more than 0 frames at `names.animation`. Note the processing time and peak GPU memory (with `nvidia-smi`) in `docs/api-notes.md`.
- [ ] **Step 3:** Commit.

### Task 5: Comparison scene and one command

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/sequence.py`, `unreal/ClappeRealV1/Content/Python/clappereal_sequence3.py`, `scripts/run-sequence3.ps1`
- Modify: `README.md` (how-to-run section), `docs/first-prototype.md` (Development status)

**Interfaces:**
- Consumes: `validate_video`, `run_names`, `ingest_video`, `process_body`, `ClappeRealError`.
- Produces: `build_comparison_sequence(animation: str, video_path: str, metahuman: str, names: RunNames) -> str`. Returns the package path of the Level Sequence asset.
- Produces: `clappereal_sequence3.py --video <path> --metahuman <package path>`. Exit code 0 on success, 1 on `ClappeRealError`; the error message goes to stderr.
- Produces: `scripts/run-sequence3.ps1 -Video <path>`. Runs the command above with UnrealEditor-Cmd.

- [ ] **Step 1:** Implement `build_comparison_sequence`. The scene contains:
  - The animation on the MetaHuman's Body track; ControlRig tracks are removed.
  - Next to the MetaHuman, a plane that plays the source video through a Media Player and Media Texture.
  - The sequence length and frame rate match the animation.
- [ ] **Step 2:** Write `clappereal_sequence3.py` and `run-sequence3.ps1`.
- [ ] **Step 3:** Try it end to end: `scripts/run-sequence3.ps1 -Video local/test-clip.mp4`. Expected: exit code 0 and the `LS_` path printed. Then open the scene in the editor and tick the four checks from the design (direction and order, timing, foot sliding, sudden direction changes).
- [ ] **Step 4:** Run it with a missing file. Expected: exit code 1 with a clear error message, without opening Unreal.
- [ ] **Step 5:** Add a "How to run" section to the README, update "Development status" in `first-prototype.md`, and commit.
