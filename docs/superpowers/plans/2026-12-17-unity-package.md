# ClappeReal for Unity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Unity package that turns a film clip into a Unity scene (gray room, sized gray humanoid playing the
performer's motion, Film_Camera, cover.jpg) without Unreal, using a new SAM 3D Body motion step in stage 1.

**Architecture:** Stage 1 (`scene/`, Python, GPU) gains `motion.py`: per-frame performer boxes, SAM 3D Body poses,
smoothing and grounding, written to an engine-neutral `motion.json`. A UPM package (`unity/com.clappereal.unity`, C#
editor code) runs stage 1 as a child process, then builds the scene from `scene.json`, `character.json` and
`motion.json`. A sample project (`unity/ClappeRealSample`) hosts the tests.

**Tech Stack:** Python 3.12 + uv + torch (cu126), SAM 3D Body (facebookresearch/sam-3d-body, checkpoint
`facebook/sam-3d-body-dinov3` or `-vith`), Unity 6000.7 (C#, Unity Test Framework), Built-in + URP.

**Spec:** `docs/superpowers/specs/2026-12-17-unity-package-design.md`

## Global Constraints

- Windows, 6 GB GPU, 16 GB RAM; Unity 6000.7.0f1 at `C:\Program Files\Unity\Hub\Editor\6000.7.0f1\Editor\Unity.exe`.
- No Unreal, no SMPL or other non-commercial model anywhere in the Unity path. SAM 3D Body (SAM License) only.
- MapAnything is unloaded before SAM 3D Body loads; they never share the GPU.
- Motion step budget: at most 10 minutes for a 6-second clip on this machine; if every frame is slower, run every 2nd
  frame and interpolate.
- "Fits" = runs on 6 GB with fp16, ViT-H backbone or lower input size; CPU offload does not count.
- `motion.json` covers the longest shot (`clip.shot`), frames numbered in clip frames.
- Render pipelines: Built-in and URP; HDRP warns and skips the cover.
- Unity settings: `ProjectSettings/ClappeReal.json` = `{"folder": "<clone>"}` only; Unity always runs stage 1 beside the
  editor.
- Unreal path and its tests stay unchanged (stage 1: 101 OK, Unreal plugin: 85 OK). Stage 1 writes `motion.json` only
  with `--motion`.
- Repo is English; README.tr.md is the Turkish copy. Film clips and frames are never committed (`local/` is ignored).
  Never commit `unreal/ClappeReal/Config/DefaultEngine.ini`; commit by path.
- Commands:
  - stage-1 tests: `cd scene && .venv/Scripts/python.exe -m unittest discover -s tests`
  - Unity tests: `"<Unity.exe>" -batchmode -nographics -projectPath unity/ClappeRealSample -runTests -testPlatform EditMode -testResults <scratch>/unity-tests.xml -logFile <scratch>/unity-tests.log` (exit 0 = all passed)

## Review Focus

1. The performer leaves the frame, is hidden, or a second person walks in: motion keeps the same person (box
   overlap), lists missing frames, and the character holds its last pose instead of jumping.
2. A clip with cuts: motion and camera cover only the longest shot, and Unity's clip and `Film_Camera` start on the
   same frame.
3. Paths with spaces, brackets or non-ASCII letters (`C:\My Clips\take[1] ç.mp4`, a Unity project under such a path)
   reach stage 1 as one argument and come back in the summary intact.
4. The user hasn't been granted Hugging Face access, or isn't logged in: stage 1 fails with a message naming the
   access request and `hf auth login`, not a traceback.
5. The package in a URP project, a Built-in project and an HDRP project: gray materials render (no pink) in the first
   two; HDRP gets a warning and no cover, and the scene still builds.

---

### Task 1: Spike — SAM 3D Body on this machine

Throwaway measurement; only the docs and the environment decision are kept.

**Files:**
- Modify: `docs/performance.md` (new section "## Body motion (SAM 3D Body)")
- Modify: `scene/pyproject.toml` and `scene/uv.lock` only if SAM 3D Body installs into stage 1's environment
- Scratch (not committed): a script running SAM 3D Body on `local/seraph_test.mp4`

**Interfaces:**
- Produces: the ledger ruling "SAM 3D Body env: scene/.venv | separate env at <path>", the backbone (dinov3 or vith),
  precision (fp32/fp16), and the measured seconds per frame. Tasks 3 and 6 read them.

- [ ] **Step 1:** Request access on Hugging Face for `facebook/sam-3d-body-dinov3` and `facebook/sam-3d-body-vith` is
  the user's job; check `hf auth whoami` and that `hf download facebook/sam-3d-body-vith --dry-run` (or listing the repo)
  works. If access is missing, stop and ask the user to request it.
- [ ] **Step 2:** Install SAM 3D Body (git dependency pinned to a commit) and MHR into `scene/` with `uv add`. Skip
  Detectron2 and MoGe2. If it needs another torch or Python, create a separate uv project `scene/motion-env/` instead.
- [ ] **Step 3:** Run it on 144 frames of `local/seraph_test.mp4` with the performer box from stage 1's DINO person
  detection and the clip's intrinsics (focal from `scene.json` camera). Record peak GPU memory (`nvidia-smi` sampling),
  seconds per frame, total time, for dinov3/vith × fp32/fp16 until one fits.
- [ ] **Step 4:** Save overlays of the MHR mesh on 4 frames to `local/showcase/motion_spike_*.jpg` and look at them.
- Expected: a configuration that fits in 6 GB and finishes 144 frames within 10 minutes (or every 2nd frame within
  10 minutes). If none fits or it won't install on Windows: stop and ask the user.
- [ ] **Step 5:** Write the measurements table to `docs/performance.md`, commit with message
  "Measure SAM 3D Body on a 6 GB card" (plus `scene/pyproject.toml`/`uv.lock` if changed).

### Task 2: Motion math (pure)

**Files:**
- Create: `scene/clappereal_scene/motion_math.py`
- Test: `scene/tests/test_motion_math.py`

**Interfaces:**
- Consumes: `scene.json` camera frames (`frame, position, forward, up, focal_mm`, `sensor_width_mm`), its axes
  (x right, y forward, z up, metres).
- Produces:
  - `BONES: tuple[str, ...]` = Hips, Spine, Chest, Neck, Head, LeftShoulder, LeftUpperArm, LeftLowerArm, LeftHand,
    RightShoulder, RightUpperArm, RightLowerArm, RightHand, LeftUpperLeg, LeftLowerLeg, LeftFoot, LeftToes,
    RightUpperLeg, RightLowerLeg, RightFoot, RightToes (Unity `HumanBodyBones` names).
  - `camera_at(frames: list[dict], frame: int) -> tuple[np.ndarray, np.ndarray]` — (R world-from-camera 3×3,
    position) at any frame: position lerped, orientation slerped between the nearest analysed frames, clamped outside.
  - `to_world(R, position, p_cam) -> np.ndarray` — camera-space point (OpenCV axes: x right, y down, z forward) to
    scene world.
  - `smooth(values: np.ndarray, missing: np.ndarray, window: int) -> np.ndarray` — temporal smoothing over frames
    (positions: centred moving average or Savitzky-Golay; quaternions: smoothed then renormalised, sign-aligned to the
    previous frame); missing frames take the last seen value.
  - `ground(roots: np.ndarray, lowest_foot_z: np.ndarray) -> np.ndarray` — shift each frame's root in z so the lower
    foot is on the floor (z = 0), smoothed.
  - `build_motion(fps, frames, roots, rotations, missing, warnings) -> dict` and
    `validate_motion(m: dict) -> list[str]` — the `motion.json` v1 shape below.
- **Ruling recorded here (plan vs spec):** `rotations` are per-bone **world-space deltas from the T-pose**
  (`bone_world = delta * rest_world`, in scene axes), not local rotations: any T-pose rig can apply them without
  knowing MHR's hierarchy, and Blender can too. Quaternions as `[w, x, y, z]`.

```
{"version": 1, "fps": 23.976, "shot": [3, 143], "units": "m",
 "axes": "x right, y forward, z up; floor z=0; origin on the floor below the first camera",
 "rest": "T-pose facing +y", "rotation_space": "world delta from rest, [w, x, y, z]",
 "bones": [...BONES], "frames": [{"frame": 3, "root": [x, y, z], "rotations": [[w,x,y,z], ...21]}, ...],
 "missing_frames": [...], "warnings": [...]}
```

- [ ] **Step 1: Write the failing tests** in `scene/tests/test_motion_math.py`:
  - `test_camera_at_hits_keys_and_halfway`: two keys at frames 0 and 10 (positions (0,0,1) and (1,0,1), forward +y
    and +x); `camera_at(.., 0)` returns key 0 exactly; at 5 the position is (0.5,0,1) and the forward is 45° between.
  - `test_camera_at_clamps_outside_keys`: frame −3 equals key 0, frame 20 equals key 10.
  - `test_to_world_point_ahead`: camera at (0,0,1) looking +y; `to_world(R, pos, [0,0,2])` == (0,2,1); `[1,0,2]`
    → (1,2,1); `[0,1,2]` (OpenCV y down) → (0,2,0).
  - `test_smooth_removes_spike_keeps_ramp`: a ramp with one +1 m spike → spike reduced below 0.35 m, ramp slope kept
    within 5%.
  - `test_smooth_fills_missing_with_last_seen`.
  - `test_smooth_quaternions_sign_flip`: alternating q and −q stay one rotation (all w > 0 after alignment).
  - `test_ground_puts_lower_foot_on_floor`: roots z = 1.0 with lowest foot z = 0.1 → roots z = 0.9.
  - `test_build_motion_validates` and `test_validate_motion_names_problems` (wrong bone count, frame outside shot,
    non-unit quaternion → messages naming the frame).
- [ ] **Step 2:** Run `cd scene && .venv/Scripts/python.exe -m unittest tests.test_motion_math -v` — Expected: errors,
  module missing.
- [ ] **Step 3:** Implement `motion_math.py` (numpy only).
- [ ] **Step 4:** Run the same command — Expected: all pass; then the whole stage-1 suite — Expected: OK.
- [ ] **Step 5:** Commit "Motion math: camera interpolation, smoothing, grounding, motion.json".

### Task 3: Motion step — SAM 3D Body over the shot

**Files:**
- Create: `scene/clappereal_scene/motion.py` (runner + CLI `python -m clappereal_scene.motion <video> <out_dir>`)
- Create: `scene/clappereal_scene/mhr_humanoid.py` (MHR joints → `BONES`, T-pose correction)
- Modify: `scene/clappereal_scene/models.py` (a `BodyModel` loader beside the existing ones; frees GPU on close)
- Modify: `scene/clappereal_scene/combined.py` (`--motion` flag: after scene + character, unload, run motion, add
  `"motion": <path>` and its warnings and timings to `result.json`)
- Test: `scene/tests/test_mhr_humanoid.py`, `scene/tests/test_motion.py`

**Interfaces:**
- Consumes: Task 1's environment/backbone/precision rulings; Task 2's functions; `scene.json` (camera, `clip.shot`,
  `clip.fps`); stage 1's DINO person detector.
- Produces:
  - `motion.run(video: str, out_dir: str, scene_path: str, stages: dict | None = None) -> dict` with keys
    `ok, error, motion (path), warnings, timings_s, total_s`; writes `<out_dir>/motion.json` and
    `<out_dir>/motion_overlay.jpg` (4 frames, mesh/skeleton projected through the camera).
  - `mhr_humanoid.to_humanoid(mhr_global_rotations: np.ndarray, rest_global: np.ndarray) -> np.ndarray` (21×4).
  - `motion.joint_error(projected: np.ndarray, detected: np.ndarray, box_height: float) -> float` — median 2D error as
    a fraction of box height; used for the acceptance check.
  - Warning names (`motion.WARNINGS`): `missing` ("the performer was not found in N of M frames"), `half_rate`
    ("analysed every 2nd frame to stay within time"), `access` (Hugging Face access missing).
- Performer boxes: DINO "person" detection per frame inside the shot, keep the box with the highest IoU with the
  previous frame's box (first frame: stage 1's performer, the largest person); no overlap above 0.3 → missing frame.
- If the measured rate from Task 1 makes 144 frames exceed 10 minutes, process every 2nd frame and slerp/lerp the
  rest (warning `half_rate`).
- Hugging Face gated/unauthenticated errors are caught and reported as: "SAM 3D Body needs Hugging Face access:
  request it at https://huggingface.co/facebook/sam-3d-body-<backbone>, then run `hf auth login`."

- [ ] **Step 1: Write the failing tests:**
  - `test_mhr_zero_pose_is_identity`: MHR rest pose in → 21 identity quaternions out.
  - `test_mhr_elbow_bend_maps_to_lower_arm`: a 90° rotation on MHR's left elbow → only `LeftLowerArm` (and
    `LeftHand`, which inherits it in world space) differ from identity, by 90°.
  - `test_track_keeps_same_person`: boxes over 5 frames with a second person appearing → the track stays on the first.
  - `test_track_marks_lost_frames_missing`: IoU < 0.3 → frame listed missing.
  - `test_joint_error_fraction`: projected = detected + 10 px, box height 200 → 0.05.
  - `test_run_with_fake_body_model_writes_valid_motion`: `stages` injects a fake detector and body model (like the
    existing combined tests) → `motion.json` passes `validate_motion`, `ok` True, frames == shot length.
  - `test_run_reports_missing_access`: fake body model raising the HF gated error → `ok` False, error names
    `hf auth login`.
  - `test_combined_motion_flag`: `combined.run(..., motion=True)` with fakes adds `motion` to `result.json`; without
    the flag there is no `motion` key (Unreal path unchanged).
- [ ] **Step 2:** Run `cd scene && .venv/Scripts/python.exe -m unittest tests.test_mhr_humanoid tests.test_motion -v`
  — Expected: errors, modules missing.
- [ ] **Step 3:** Implement `mhr_humanoid.py`, `motion.py`, the `BodyModel` loader and the `--motion` flag.
- [ ] **Step 4:** Run those tests — Expected: PASS; whole stage-1 suite — Expected: OK (101 + new).
- [ ] **Step 5:** Hand run: `.venv/Scripts/python.exe -m clappereal_scene.combined ../local/seraph_test.mp4 <scratch>/seraph --motion`.
  Expected: exit 0; motion step ≤ 10 min (timings in `result.json`); `motion_overlay.jpg` lines up with the performer
  by eye (copy to `local/showcase/`); `joint_error` ≤ 0.10 on ≥ 80% of frames (print the per-frame list).
- [ ] **Step 6:** Commit "Body motion from SAM 3D Body (motion.json)"; add the measured times to
  `docs/performance.md` in the same commit.

### Task 4: Unity package skeleton and pure C#

**Files:**
- Create: `unity/com.clappereal.unity/package.json` (name `com.clappereal.unity`, version `0.1.0`, unity `6000.0`,
  displayName "ClappeReal"), `Editor/ClappeReal.Editor.asmdef` (Editor only), `Tests/Editor/ClappeReal.Editor.Tests.asmdef`
- Create: `unity/com.clappereal.unity/Editor/Settings.cs`, `Editor/Axes.cs`, `Editor/SceneFile.cs`,
  `Editor/MotionFile.cs`, `Editor/CharacterFile.cs`, `Editor/Sizing.cs`
- Create: `unity/ClappeRealSample/` (URP template project; `Packages/manifest.json` references the package with
  `"com.clappereal.unity": "file:../../com.clappereal.unity"` and `testables` lists it)
- Modify: `.gitignore` (Unity `Library/`, `Temp/`, `Logs/`, `UserSettings/`, `obj/`, `Assets/ClappeReal/` generated
  output in the sample)
- Test: `unity/com.clappereal.unity/Tests/Editor/*Tests.cs`

**Interfaces:**
- Produces (namespace `ClappeReal.Editor`):
  - `Settings.Load(string projectSettingsDir) -> Settings` (never throws; backslash-tolerant like the Unreal plugin),
    `Settings.Save`, `Settings.Folder`, `Settings.CheckFolder(string folder) -> string` (null when usable; messages name
    "ClappeReal folder", "scripts" or "Set up stage 1").
  - `Axes.Position(float[] sceneXYZ) -> Vector3` = (x, z, y); `Axes.Rotation(float[] wxyz) -> Quaternion` (scene
    right-handed z-up → Unity left-handed y-up); `Axes.LookRotation(forward, up) -> Quaternion`.
  - `SceneFile.Load(path)`, `MotionFile.Load(path)`, `CharacterFile.Load(path)` — `JsonUtility`-friendly classes
    mirroring the JSON; `MotionFile.Validate() -> List<string>`.
  - `Sizing.BoneScale(CharacterFile c, string segment, float mannequinLength) -> float` (1 when the segment isn't used).

- [ ] **Step 1: Write the failing tests:** `AxesTests.Position_SwapsYAndZ` ((1,2,3) → (1,3,2));
  `AxesTests.Rotation_90AboutSceneZ_Is90AboutUnityY` (sign checked: scene +x turning toward +y maps to Unity +x
  turning toward +z); `AxesTests.LookRotation_SceneForwardY_IsUnityForwardZ`;
  `SettingsTests.Load_MissingFile_GivesNullFolder`, `Load_BackslashPath`, `Load_Corrupt_GivesDefaults`;
  `MotionFileTests.Load_Sample_HasBonesAndFrames` (a small `Tests/Editor/Data/motion_sample.json`),
  `Validate_WrongRotationCount_NamesFrame`; `SizingTests.UnusedSegment_ScaleIsOne`, `UsedSegment_RatioOfLengths`.
- [ ] **Step 2:** Run the Unity test command (Global Constraints) — Expected: exit non-zero, compile errors or failures.
- [ ] **Step 3:** Implement the classes.
- [ ] **Step 4:** Run the Unity test command — Expected: exit 0, all passed (read the XML's `result="Passed"`).
- [ ] **Step 5:** Commit "Unity package skeleton: settings, axes, file readers".

### Task 5: Scene builder

**Files:**
- Create: `unity/com.clappereal.unity/Editor/SceneBuilder.cs`, `Editor/Materials.cs`, `Editor/CameraBuilder.cs`,
  `Editor/CharacterBuilder.cs`, `Editor/MotionClip.cs`, `Editor/Batch.cs`
- Create: `unity/com.clappereal.unity/Runtime/Mannequin/` — a CC0 rigged humanoid FBX with its `LICENSE.txt`
  (CC0 only; e.g. Quaternius or Kenney), imported as Humanoid
- Test: `unity/com.clappereal.unity/Tests/Editor/SceneBuilderTests.cs`, `MotionClipTests.cs`

**Interfaces:**
- Consumes: Task 4's readers and `Axes`; stage-1 output folder (`scene.json`, `character/character.json`,
  `motion.json`, `result.json`).
- Produces:
  - `SceneBuilder.Build(string stage1OutDir, string clipName) -> BuildResult` (`ScenePath`, `Warnings`,
    `CoverFrame`, `FilmCamera`); creates `Assets/ClappeReal/<clip>_<yyyyMMdd_HHmmss>/` with the `.unity` scene,
    materials, the `AnimationClip` and `AnimatorController`.
  - `Materials.Gray(string name) -> Material` — URP `Universal Render Pipeline/Lit` or Built-in `Standard`, by
    `GraphicsSettings.currentRenderPipeline`; HDRP → returns Built-in-free fallback and adds warning "HDRP is not
    supported yet: materials may look wrong and no cover is rendered".
  - `CameraBuilder.Build(SceneFile s, float fps) -> Camera` named `Film_Camera` with an `AnimationClip` keyed at each
    analysed frame (position, rotation, field of view from `focal_mm` and sensor height), time = (frame − shot start)/fps.
  - `CharacterBuilder.Build(CharacterFile c, SceneFile s) -> Animator` — mannequin instance, bones scaled with
    `Sizing`, placed at `performer.position` facing `performer.facing` (fallback: 3 m in front of the camera, warning).
  - `MotionClip.Build(MotionFile m, Animator a) -> AnimationClip` — for each frame set bone world rotations
    (`delta * restWorld`) and hips position on the T-posed avatar, read `HumanPoseHandler.GetHumanPose`, write the
    muscle and root curves; time = (frame − shot start)/fps; missing frames are simply not keyed.
  - `Batch.BuildFromCommandLine()` — `-executeMethod ClappeReal.Editor.Batch.BuildFromCommandLine -clappeOut <dir>`
    for hand checks.
- Room parts: one cube per part, size and centre via `Axes`, yaw about Unity Y, named as in `scene.json`, parented
  under `Room`; openings are skipped like in Unreal's Sequence 1 (or built as in Unreal: follow
  `unreal/.../scene_import.py`).

- [ ] **Step 1: Write the failing tests:** `SceneBuilderTests.Build_SampleOut_CreatesRoomCameraCharacter` (a small
  fixture out-dir under `Tests/Editor/Data/out/` with 3 parts, 2 camera keys, 4 motion frames → scene asset exists;
  `Room` has 3 children with the converted sizes; `Film_Camera` clip has 2 keys at times 0 and (k1−k0)/fps;
  `Character` has an `Animator` with a clip of 4 frames); `MotionClipTests.IdentityDeltas_GiveTPoseMuscles`
  (all-identity rotations → muscles equal the avatar's T-pose muscles within 0.01);
  `MotionClipTests.MissingFrames_NotKeyed`; `SceneBuilderTests.NoPerformer_FallbackWarning`.
- [ ] **Step 2:** Run the Unity test command — Expected: failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the Unity test command — Expected: exit 0.
- [ ] **Step 5:** Hand check: Unity batch build from Task 3's seraph output, open the scene in the sample project,
  press Play: the character walks as in the clip and `Film_Camera` follows; screenshot to `local/showcase/`.
- [ ] **Step 6:** Commit "Build the Unity scene from stage 1's files".

### Task 6: Menu, stage 1 runner, cover, summary

**Files:**
- Create: `unity/com.clappereal.unity/Editor/Menu.cs`, `Editor/Stage1Runner.cs`, `Editor/Cover.cs`,
  `Editor/SummaryWindow.cs`, `Editor/Jobs.cs`
- Test: `unity/com.clappereal.unity/Tests/Editor/JobsTests.cs`

**Interfaces:**
- Consumes: Tasks 4–5; stage 1 CLI `python -m clappereal_scene.combined <video> <out> --motion` and
  `python -m clappereal_scene.cover <video> <frame> <unity.png> <cover.jpg>`.
- Produces:
  - Menu items under `Tools/ClappeReal/`: "Whole scene from video...", "Set up stage 1...", "Settings...".
  - `Jobs.Stage1Arguments(string video, string outDir) -> string` (each argument quoted for `ProcessStartInfo`;
    survives spaces, brackets and non-ASCII), `Jobs.OutDir(string projectRoot, string video, DateTime t) -> string`
    (`<project>/Library/ClappeReal/<stem>_<yyyyMMdd_HHmmss>`; stem rule as the scripts'),
    `Jobs.SummaryText(result, BuildResult, coverPath) -> string`.
  - `Stage1Runner.Run(video, outDir) -> bool` — `Process` with `UseShellExecute=false`, stdout/stderr to
    `outDir/stage1.log` (UTF-8, `PYTHONUTF8=1`), `EditorUtility.DisplayCancelableProgressBar` polling every 0.5 s,
    Cancel → `taskkill /T /F /PID`, delete `outDir`; non-zero exit → dialog with the log's last 15 lines.
  - `Cover.Render(Camera filmCamera, int frame, string png)` (sample the camera clip at that frame, `Camera.Render`
    into a RenderTexture, `EncodeToPNG`), then stage 1's cover CLI; failure → warning, run goes on.
  - One run at a time (a static flag cleared in `finally`).
- Set up stage 1: needs `uv` on PATH, opens `cmd /k uv sync --project <folder>/scene --locked` (plus the motion env if
  Task 1 made one), then a dialog explaining the Hugging Face access request and `hf auth login`.

- [ ] **Step 1: Write the failing tests:** `JobsTests.Stage1Arguments_KeepsPathWhole` (video
  `C:\My Clips\take[1] ç.mp4` → parsing the argument string with `CommandLineToArgvW` rules gives it back as one
  argument); `JobsTests.OutDir_StemRule` (`My Clip (final).mp4` → `My_Clip_final_...`); `JobsTests.SummaryText_Lists`
  (warnings, measured height, "Done in X s", scene path); `JobsTests.SummaryText_Failure` ("ClappeReal: <error>").
- [ ] **Step 2:** Run the Unity test command — Expected: failures.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the Unity test command — Expected: exit 0.
- [ ] **Step 5:** Hand checks in the sample project: menu shows 3 items; cancelling the file dialog does nothing;
  Whole scene on `local/seraph_test.mp4` → progress bar, scene opens, summary window, `cover.jpg` (copy to
  `local/showcase/`); Cancel mid stage 1 → no python left, no scene; a second run is refused while one runs.
- [ ] **Step 6:** Commit "Tools > ClappeReal in Unity: run stage 1, build, cover, summary".

### Task 7: Docs and the film clips

**Files:**
- Modify: `README.md`, `README.tr.md` (section "Unity" / "Unity" after the Unreal plugin section: install by git URL
  `https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity`, Set up stage 1, Hugging Face access,
  Built-in/URP, HDRP not yet, what you get), `docs/performance.md` (Unity run times on the four clips)

- [ ] **Step 1:** Run Whole scene in Unity on `local/bane.mp4`, `local/dune.mp4`, `local/parasite.mp4` (copy from the
  paths in memory if missing) and seraph_test; record times and warnings; save covers to `local/showcase/` (never
  committed).
- Expected: each run finishes or ends in a clear dialog; the character lines up with the performer by eye.
- [ ] **Step 2:** Write the README sections and the performance table; run both suites (stage 1, Unity).
- [ ] **Step 3:** Commit "Document the Unity package".
