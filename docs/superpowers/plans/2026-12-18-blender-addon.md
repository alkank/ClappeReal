# ClappeReal Blender Add-on Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Blender 5.3 add-on (File ▸ ClappeReal) that runs stage 1 on a video and builds the room, `Film_Camera`, an
animated gray mannequin and `cover.jpg` in a new Blender scene, matching the Unity package.

**Architecture:** A Blender extension in `blender/clappereal/`. Pure modules (no `bpy`: readers, jobs, lengths, pose
math via `mathutils` only where needed) are ports of the Unity package's C#; `bpy` modules build the scene. Stage 1 runs
as a child process polled by a modal operator. Tests run headless in Blender.

**Tech Stack:** Blender 5.3 Python (bpy, mathutils, bundled numpy), unittest; stage 1 unchanged (`scene/`).

**Spec:** `docs/superpowers/specs/2026-12-18-blender-addon-design.md`

## Global Constraints

- Blender ≥ 5.0 in `blender_manifest.toml`, extension id `clappereal`, license `SPDX:MIT`; tested on Blender 5.3.
- No third-party Python packages in the add-on; stage 1 stays in `scene/.venv`, invoked as
  `python -m clappereal_scene.combined <video> <outDir> --motion`, env `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`.
- Scene axes = Blender axes (x right, y forward, z up, metres): positions copy straight through.
- Behaviour and text match the Unity package (`unity/com.clappereal.unity/Editor/*.cs`) unless this plan says
  otherwise; warning texts copy `Jobs.WarningText`.
- Never commit film clips or frames; showcase images go to `local/showcase/`.
- Test command (exit 0 = pass), from the repo root:
  `"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --factory-startup --python-exit-code 1 --python blender/tests/run.py`
- Fixture: Unity's `unity/com.clappereal.unity/Tests/Editor/Data/out/` (scene.json shot [10,13], fps 24, 3 parts,
  2 camera keys; character/character.json; motion.json 4 identity frames, hip_height_m 0.9). Not copied.

## Review Focus

1. A video path with spaces, brackets and non-ASCII (`C:\My Clips\take[1] ç.mp4`) reaches stage 1 as one argument
   and the output folder name is ASCII — Task 1 `test_arguments_keep_path_whole`, `test_out_dir_stem_rule`.
2. A fractional frame rate (23.976) plays at the clip's speed — Task 2 `test_fractional_fps_uses_fps_base`.
3. The user's open scenes stay untouched, and two builds of the same clip give two scenes — Task 2
   `test_build_twice_keeps_user_scene`.
4. No `motion.json` (or `motion_failed`): room and camera still built, the character stands at the performer —
   Task 3 `test_no_motion_places_character_at_performer`.
5. Cancel mid stage 1 leaves no Python process and no output folder — Task 4 `test_cancel_kills_tree_and_removes_out`.

---

### Task 1: Extension skeleton, readers, jobs and the test runner

**Files:**
- Create: `blender/clappereal/blender_manifest.toml`, `blender/clappereal/__init__.py` (register/unregister only,
  empty menu for now), `blender/clappereal/files.py`, `blender/clappereal/jobs.py`, `blender/clappereal/prefs.py`
- Create: `blender/tests/run.py`, `blender/tests/test_files.py`, `blender/tests/test_jobs.py`

**Interfaces:**
- Produces (`files.py`): `load_scene(path) -> dict`, `load_character(path) -> dict | None`,
  `load_motion(path) -> dict | None` (None when missing; raises `ValueError` listing problems when invalid, same rules
  as `MotionFile.Validate` incl. finite numbers), `load_result(path) -> dict`.
- Produces (`jobs.py`): `VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi")`, `WARNING_TEXT: dict[str, str]`,
  `stage1_args(python, video, out_dir) -> list[str]`, `cover_args(python, video, frame, png, jpg) -> list[str]`,
  `stem(video) -> str`, `out_dir(output_folder, video, now: datetime) -> str`,
  `summary_text(result: dict, scene_name: str | None, cover: str | None, character: dict | None,
  warnings: list[str]) -> str`, `check_folder(folder) -> str | None`, `python_exe(folder) -> str`,
  `free_gpu_mb(nvidia_smi_output: str) -> int | None`.
- Produces (`prefs.py`): `ClappeRealPreferences` (AddonPreferences, `bl_idname = __package__`) with `folder`
  (DIR_PATH) and `output_folder` (DIR_PATH, default `~/Documents/ClappeReal`), `get_prefs(context)`.

- [ ] **Step 1: Write the test runner and failing tests**

`run.py`: put `blender/` on `sys.path`, `unittest.defaultTestLoader.discover("blender/tests")`, run, `sys.exit(0 if ok
else 1)`. Tests (args are lists, so quoting is `subprocess`'s job; the test checks the list):

```python
def test_arguments_keep_path_whole(self):
    args = jobs.stage1_args(r"C:\cr\scene\.venv\Scripts\python.exe", r"C:\My Clips\take[1] ç.mp4", "C:\\out\\")
    self.assertEqual(args[1:], ["-m", "clappereal_scene.combined", r"C:\My Clips\take[1] ç.mp4", "C:\\out\\", "--motion"])

def test_out_dir_stem_rule(self):
    now = datetime(2026, 12, 18, 10, 15, 0)
    self.assertEqual(jobs.out_dir(r"C:\Out", r"D:\v\My Clip (final).mp4", now), os.path.join(r"C:\Out", "My_Clip_final_20261218_101500"))
    self.assertTrue(os.path.basename(jobs.out_dir(r"C:\Out", "ççç.mp4", now)).startswith("video_"))

def test_summary_lists(self):  # same lines as Unity's SummaryText_Lists
    text = jobs.summary_text({"ok": True, "warnings": ["missing", "something_new"], "total_s": 270.5,
                              "timings_s": {"reconstruct": 60, "motion_pose": 52}},
                             "seraph_20261218_101500", r"C:\out\cover.jpg", {"height_m": 1.75, "sized": True}, [])
    for line in ("Warning: the performer was not found in some frames", "Warning: something_new",
                 "Measured height: 1.75 m", r"Cover: C:\out\cover.jpg",
                 "Done in 270.5 s (reconstruct 60 s, motion_pose 52 s).", "Scene: seraph_20261218_101500"):
        self.assertIn(line, text)

def test_summary_failure(self):
    self.assertEqual(jobs.summary_text({"ok": False, "error": "No person found in the shot"}, None, None, None, []),
                     "ClappeReal: No person found in the shot")

def test_summary_motion_failed_names_error(self):  # "Motion error: CUDA out of memory"

def test_free_gpu_mb(self):
    self.assertEqual(jobs.free_gpu_mb("1544 MiB, 6144 MiB\n"), 4600)
    self.assertIsNone(jobs.free_gpu_mb(""))
```

`test_files.py`: the fixture loads (shot `[10, 13]`, 3 parts, motion 4 frames, `hip_height_m` 0.9); a motion with a
NaN root or a non-unit quaternion raises `ValueError`; a missing motion path returns None; `check_folder` messages
for a missing folder, no `scene/pyproject.toml`, no venv python (Unity's three texts, "Tools > ClappeReal" written as
"File > ClappeReal").

- [ ] **Step 2: Run** the test command. Expected: errors importing `jobs`/`files`, exit 1.
- [ ] **Step 3: Implement** `files.py`, `jobs.py`, `prefs.py`, manifest and `__init__.py` (registers the preferences).
`free_gpu_mb` = total − used from `nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader`.
- [ ] **Step 4: Run** the test command. Expected: exit 0.
- [ ] **Step 5: Commit** `blender/` — "Blender add-on skeleton: readers, jobs, preferences".

### Task 2: Room, Film_Camera and the scene

**Files:**
- Create: `blender/clappereal/build_scene.py`, `blender/tests/test_build_scene.py`

**Interfaces:**
- Consumes: `files.load_scene`, `files.load_motion`.
- Produces: `camera_rotation(forward, up) -> mathutils.Quaternion`, `focal_at(keys, frame)`,
  `build(out_dir: str, name: str) -> BuildResult` where `BuildResult` is a dataclass
  `(scene: bpy.types.Scene, warnings: list[str], cover_frame: int)`; Task 3 adds the character inside `build`.
  Scene frame `f` of the clip maps to Blender frame `f - shot[0] + 1`.

- [ ] **Step 1: Write failing tests**

```python
def test_camera_rotation_looks_along_forward(self):
    q = build_scene.camera_rotation((0, 1, 0), (0, 0, 1))
    m = q.to_matrix()
    self.assertVectorEqual(m @ Vector((0, 0, -1)), (0, 1, 0))  # Blender cameras look down local -Z
    self.assertVectorEqual(m @ Vector((0, 1, 0)), (0, 0, 1))   # local +Y is up

def test_build_fixture_creates_room_camera(self):
    r = build_scene.build(FIXTURE, "sample")
    s = r.scene
    self.assertEqual(len(s.collection.children["Room"].objects), 3)  # one cube per part; the sun sits outside Room
    cam = s.objects["Film_Camera"]; self.assertIs(s.camera, cam)
    self.assertEqual((s.frame_start, s.frame_end), (1, 4))
    self.assertEqual(s.render.fps, 24)
    s.frame_set(4)  # clip frame 13: camera at x 0.3, lowered by floor_offset when the motion has it
    self.assertAlmostEqual(cam.matrix_world.translation.x, 0.3, places=3)
    self.assertEqual(r.cover_frame, 10)

def test_fractional_fps_uses_fps_base(self):  # a copy of the fixture with fps 23.976 → fps 24, fps_base 24/23.976 (±1e-4)

def test_build_twice_keeps_user_scene(self):
    user = bpy.context.scene; len_before = len(user.objects)
    a = build_scene.build(FIXTURE, "sample"); b = build_scene.build(FIXTURE, "sample")
    self.assertIn(user.name, bpy.data.scenes); self.assertEqual(len(user.objects), len_before)
    self.assertNotEqual(a.scene.name, b.scene.name)
```

- [ ] **Step 2: Run.** Expected: import error, exit 1.
- [ ] **Step 3: Implement.** Scene name `"{name}_{yyyyMMdd_HHmmss}"`, suffixed `_2`, `_3`... when taken; new scene
  becomes the window's scene. Cube per part: location `center`, dimensions `size`, rotation z = `radians(yaw_deg)`
  (check the sign against Unity's `Euler(0, -yaw, 0)` after its axis swap: a part with yaw 30 must cover the same
  floor area in both). One gray Principled material shared (base 0.5), named `ClappeReal_Gray`. Sun: angle 45° down.
  Camera rotation from forward/up: columns X = forward × up, Y = up, Z = −forward. Keys: as Unity `CameraBuilder.Build`
  (camera keys, or every motion frame lowered by `floor_offset`), `rotation_mode = 'QUATERNION'` with sign continuity,
  `lens` = focal, `sensor_fit = 'VERTICAL'`, `sensor_height` from scene.json. `fps` = `round(fps)`, `fps_base` =
  `round(fps)/fps`. Render resolution = `clip.size` (h, w).
- [ ] **Step 4: Run.** Expected: exit 0.
- [ ] **Step 5: Commit** — "Blender: room, Film_Camera and the scene from stage 1".

### Task 3: The mannequin and its motion

**Files:**
- Create: `blender/clappereal/character.py`, `blender/tests/test_character.py`
- Modify: `blender/clappereal/build_scene.py` (call the character builder)

**Interfaces:**
- Consumes: `files.load_character`, `files.load_motion`, `build_scene.build`.
- Produces: `MANNEQUIN: dict[str, float]` (Unity's table), `lengths(character, hip_height) -> dict[str, float]`
  (Unity `CharacterBuilder.Lengths`), `build_character(scene, character, scene_json, motion, material, warnings) ->
  bpy.types.Object` (the armature, named `Character`).

- [ ] **Step 1: Write failing tests**

```python
def test_lengths_follow_motion_body(self):  # port of Unity's Lengths_UnmeasuredSegmentsFollowTheMotionsBody (same numbers)
def test_lengths_no_motion_keep_mannequin(self):  # port of Lengths_NoMotion_KeepsMannequinForUnmeasured

def test_identity_deltas_give_rest_pose(self):
    arm = build_scene.build(FIXTURE, "sample").scene.objects["Character"]
    bpy.context.scene.frame_set(2)
    for pb in arm.pose.bones:
        self.assertLess(pb.rotation_quaternion.rotation_difference(Quaternion()).angle, 1e-4, pb.name)
    self.assertEqual(len(arm.pose.bones), 21)

def test_delta_rotates_world_orientation(self):
    # fixture copy where frame 11's LeftLowerArm delta is 90° about +z: the posed forearm's world direction is the rest
    # direction rotated 90° about +z, and its child LeftHand follows (world rest dir rotated the same)

def test_hips_follow_root(self):  # posed Hips head (world) == motion root at each keyed frame (±1e-3)

def test_no_motion_places_character_at_performer(self):
    # fixture copy without motion.json: build succeeds, warnings contain Unity's NoMotionWarning text,
    # Character's world location == performer.position, facing performer.facing
```

- [ ] **Step 2: Run.** Expected: import error, exit 1.
- [ ] **Step 3: Implement.** Armature at the origin with a motion (at the performer otherwise, as Unity `Build`),
  bones placed like Unity's `CharacterBuilder.Build` with Unity (x, y, z) → Blender (x, z, y), T-pose facing +y, left
  arm along −x, soles at z 0, bone tails toward each child. Capsule meshes (gray) parented to bones (`parent_type =
  'BONE'`). Keying, per motion frame, bones in depth order, with `rest` = the bone's rest rotation in armature space
  (`bone.matrix_local.to_quaternion()`) and `Δ`, `Δp` the bone's and its parent's world deltas from `motion.json`
  (wxyz; parent identity for Hips):

  ```
  pose_bone.rotation_quaternion = rest.inverted() @ Δp.inverted() @ Δ @ rest
  hips.location (bone local) = rest_hips.inverted() @ (root - hips_rest_head)
  ```

  Keep quaternion sign continuous per bone; frames as Blender frames (Task 2 mapping).
- [ ] **Step 4: Run.** Expected: exit 0.
- [ ] **Step 5: Commit** — "Blender: the mannequin sized from stage 1, keyed from motion.json".

### Task 4: Menu, stage-1 runner, cover and summary

**Files:**
- Create: `blender/clappereal/runner.py`, `blender/clappereal/cover.py`, `blender/clappereal/ops.py`
  (operators, File ▸ ClappeReal menu, summary popup)
- Modify: `blender/clappereal/__init__.py`
- Create: `blender/tests/test_runner.py`, `blender/tests/test_cover.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `runner.Stage1` with `start(python, args, cwd, log_path)`, `poll() -> int | None` (exit code once done),
  `last_line() -> str`, `cancel()` (taskkill `/T /F /PID`, waits, then the caller deletes outDir);
  `cover.render(scene, frame, png)`, `cover.make(folder, video, scene, frame, out_dir, warnings) -> str | None`;
  operators `CLAPPEREAL_OT_whole_scene`, `CLAPPEREAL_OT_setup_stage1`, `CLAPPEREAL_OT_settings`; menu
  `TOPBAR_MT_file_clappereal` added to `TOPBAR_MT_file`.

- [ ] **Step 1: Write failing tests**

```python
def test_runner_logs_utf8_and_exit_code(self):
    # start sys.executable (Blender's python) with -c printing "ç ok" and exiting 3: poll() → 3, log holds "ç ok"

def test_cancel_kills_tree_and_removes_out(self):
    # start a python that spawns a sleeping child python (60 s) and sleeps; cancel(): both PIDs gone within 10 s
    # (tasklist), and ops.cancel_cleanup(out_dir) removes the folder

def test_cover_renders_png_at_film_size(self):
    r = build_scene.build(FIXTURE, "sample"); png = os.path.join(tmp, "v.png")
    cover.render(r.scene, r.cover_frame, png)
    # image exists, size 64 x 48 (clip.size [48, 64])

def test_menu_registered(self):
    # after clappereal.register(): the three operator idnames exist in bpy.ops.clappereal
```

- [ ] **Step 2: Run.** Expected: failures/import errors, exit 1.
- [ ] **Step 3: Implement.**
  - Whole scene: invoke → check `check_folder` (error report), file browser filtered to `VIDEO_EXTENSIONS`; execute →
    `free_gpu_mb` under 5000 → confirm dialog "Less than 5 GB of GPU memory is free: close other GPU apps. Run
    anyway?"; start `Stage1`, modal timer 0.5 s; status bar text `ClappeReal stage 1 mm:ss  <last line>`; Esc →
    cancel + delete outDir + "ClappeReal: cancelled"; exit ≠ 0 → popup with `result.json` error (if any) and the
    log's last 15 lines; success → `build_scene.build`, `cover.make`, `summary_text`, print it and show a popup with
    the lines plus *Open cover* and *Show stage-1 files* buttons. A class-level flag allows one run at a time.
  - Cover: Workbench engine, Solid lighting Studio, color Material, resolution from `clip.size`, frame set, render
    write still to `outDir/blender_view.png`, then `cover_args` via subprocess (60 s timeout); failure → warning
    `"no cover: <message>"`, return None. Restore the scene's previous engine and frame.
  - Set up stage 1: same checks and batch file as Unity `Menu.SetupScript` (written to `%TEMP%/clappereal_setup.cmd`,
    `%` in the folder doubled), opened with `cmd /k`; then a popup with the Hugging Face steps.
  - Settings: `bpy.ops.preferences.addon_show(module=__package__)`.
- [ ] **Step 4: Run.** Expected: exit 0.
- [ ] **Step 5: Hand checks** in Blender's window: install the built zip (`blender --command extension build
  --source-dir blender/clappereal --output-dir local/`), File ▸ ClappeReal shows three items; Settings opens
  preferences; a whole run on `local/seraph_test.mp4` gives the scene, Space plays, cover saved to
  `local/showcase/blender_cover_seraph.jpg`; Esc mid stage 1 leaves no python.exe from stage 1 and no outDir.
- [ ] **Step 6: Commit** — "File > ClappeReal in Blender: run stage 1, build, cover, summary".

### Task 5: Docs and the film clips

**Files:**
- Modify: `README.md`, `README.tr.md` (section "Blender" after "Unity": build the zip, install from disk, settings,
  set up stage 1, Hugging Face access, what you get, poses may differ slightly from Unity at wrists/shoulders),
  `docs/performance.md` (Blender runs), `.gitignore` if the build zip lands in the repo tree

- [ ] **Step 1:** Run the whole scene in Blender on `local/parasite.mp4`, `local/bane.mp4`, `local/dune.mp4` (batch
  wrapper allowed, like Unity's throwaway `ClappeWhole`); record times and warnings; covers to `local/showcase/`.
- Expected: each finishes or ends in a clear message; seraph's cover lines up with `unity_cover_seraph.jpg` by eye.
- [ ] **Step 2:** Write the README sections and the performance rows; run the Blender suite and stage 1's suite.
- [ ] **Step 3: Commit** — "Document the Blender add-on".
