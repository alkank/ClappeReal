# Combined Scene Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command turns a clip into one Unreal level with Sequence 1's blockout, Sequence 2's sized character standing where the performer stands, `Film_Camera`, and a `cover.jpg`.

**Architecture:** Stage 1 (`scene/`) reconstructs the clip once and runs the existing scene and character measurements on the same views; a new `performer` block in `scene.json` gives the performer's floor position and facing in the scene's world. Stage 2 reuses `CharacterBuild` for sizing and solving, then builds Sequence 1's level and places the character so its animated feet and hips match the performer at the frame used. The cover is a screenshot through `Film_Camera`, composed beside the film frame by stage-1 Python.

**Tech Stack:** Python 3.12 (scene venv: numpy, cv2), Unreal 5.9 Python, PowerShell 5.1.

**Spec:** `docs/superpowers/specs/2026-12-15-combined-scene-design.md`

## Global Constraints

- Command: `.\scripts\run-scene.ps1 -Video clip.mp4` (UTF-8 BOM, CRLF, like the other scripts; `-Python` default resolved in the body).
- One level `MAP_<stem>_combined`, sequence `LS_<stem>_combined`, folder `/Game/ClappeReal/<stem>_<yyyyMMdd_HHmmss>_combined`.
- Feet on the blockout floor (world z = 0). Facing from the hips.
- No performer position → character on the floor 3 m in front of the first camera, facing it, warning text exactly: `the performer's position was not found; the character is placed in front of the camera`.
- `scene.json` stays version 1; `performer` is optional, so old files still validate.
- Existing `run-sequence1/2/3.ps1` behaviour unchanged. No new models. Film frames never committed.

## Review Focus

1. Performer seen from behind (facing away from the camera): yaw must point away from the camera, not toward it → `test_facing_away_from_camera` (Task 1).
2. Ankles found only in a later analysed frame: the placement must use that frame, both in stage 1 and when sampling the animation → `test_uses_first_frame_with_ankles_and_hips` (Task 1), `place_actor` takes the frame's pose (Task 3).
3. Ankles lifted below or above the floor plane: the position is dropped to z = 0 → `test_position_is_on_the_floor` (Task 1).
4. Animation whose own facing at that frame isn't +X: the actor yaw must compensate → `test_place_actor_compensates_animation_facing` (Task 3).
5. Old `scene.json` without `performer`, and a malformed `performer` → `test_scene_without_performer_is_valid`, `test_bad_performer_is_rejected` (Task 1).

---

### Task 1: Locate the performer in the scene's world

**Files:**
- Create: `scene/clappereal_scene/performer.py`
- Modify: `scene/clappereal_scene/scene_file.py` (validate optional `performer`)
- Test: `scene/tests/test_performer.py`, `scene/tests/test_scene_file.py`

**Interfaces:**
- Produces: `locate(keypoints_3d: list[list | None], frames_used: list[int], R: list, t: list) -> dict | None` returning `{"frame": int, "position": [x, y, 0.0], "facing": [fx, fy, 0.0]}` (metres, unit facing) or None.
- `keypoints_3d[i]` is the 17×3 COCO list (NaN-able, from `character.lift`) for `frames_used[i]`, in reconstruction coordinates; world = `p @ R.T + t` (same as `geometry.Alignment.apply`).

- [ ] **Step 1: Write the failing tests** (`test_performer.py`, identity alignment unless stated)
  - `test_position_is_on_the_floor`: ankles at (1.0, 3.0, 0.08) and (1.2, 3.0, -0.04) → `position == [1.1, 3.0, 0.0]` (atol 1e-6).
  - `test_facing_toward_camera`: camera looks +y; performer faces the camera, so their right hip is at −x... left_hip (1.2, 3, 0.9), right_hip (1.0, 3, 0.9) → `facing ≈ [0, -1, 0]`.
  - `test_facing_away_from_camera`: left_hip (1.0, 3, 0.9), right_hip (1.2, 3, 0.9) → `facing ≈ [0, 1, 0]`.
  - `test_uses_first_frame_with_ankles_and_hips`: frames_used [0, 11, 22], first entry None, second missing an ankle (NaN), third complete → `frame == 22`.
  - `test_alignment_is_applied`: R = 90° about z, t = (0, 0, 0.5) → position and facing rotated accordingly, z of position 0.
  - `test_none_when_never_found`: all entries None or incomplete → `None`.
  - In `test_scene_file.py`: `test_scene_without_performer_is_valid` (existing minimal scene validates), `test_bad_performer_is_rejected` (`performer: {"frame": 0, "position": [1, 2], "facing": [0, 1, 0]}` → an error mentioning `performer`).
- [ ] **Step 2: Run** `scene/.venv/Scripts/python.exe -m unittest discover -s scene/tests` — Expected: the new tests fail (ImportError / missing validation).
- [ ] **Step 3: Implement `locate`**: needs left/right ankle and left/right hip (COCO names via `character._K`); position = mean ankles in world with z set to 0; facing = cross((0,0,1), right_hip − left_hip) in world, z dropped, normalised (None if its length < 1e-6). `validate`: if `performer` present, `frame` int, `position` and `facing` vec3.
- [ ] **Step 4: Run** the suite — Expected: OK.
- [ ] **Step 5: Commit** `git commit -m "Locate the performer on the scene's floor" -- <files>`

### Task 2: One stage-1 run for scene and character

**Files:**
- Modify: `scene/clappereal_scene/pipeline.py` (result gets `alignment: {"R": 3×3 list, "t": 3 list}`), `scene/clappereal_scene/character.py` (result gets `frames_used` and `keypoints_3d`, a list aligned with frames_used: the lifted 17×3 list, NaN as null, or None when no person)
- Create: `scene/clappereal_scene/combined.py` (with `main()` for `python -m clappereal_scene.combined <video> <out_dir> [--frames N]`)
- Test: `scene/tests/test_combined.py`; extend `test_character_run.py` and `test_pipeline.py` with one assertion each on the new result keys.

**Interfaces:**
- Consumes: `performer.locate` (Task 1), `pipeline.run`, `character.run`, `scene_file.validate/write_scene`.
- Produces: `run(video, out_dir, frames=12, stages=None, run_scene=pipeline.run, run_character=character.run) -> dict` with `ok, error, scene (path), character (path), performer (dict|None), warnings (list[str]), timings_s, total_s`; writes `out_dir/scene.json` (+`performer` when found), `out_dir/character/character.json`, `out_dir/result.json`.

- [ ] **Step 1: Write the failing tests** (`test_combined.py`, fake `run_scene`/`run_character` that write minimal valid files and return result dicts)
  - `test_reconstructs_once`: a counting fake reconstruct passed via `stages["reconstruct"]` and both fakes call it → called once; both fakes received the same views object.
  - `test_performer_written_to_scene`: fake character returns keypoints for frame 0 → `scene.json` has `performer.position[2] == 0.0`, result `performer` equals it.
  - `test_missing_performer_warns`: keypoints all None → no `performer` key, `warnings == ["performer"]`, `ok` True.
  - `test_character_failure_fails_run`: fake character returns `ok False, error "No person found: ..."` → result `ok False` with that error.
  - In existing run tests: `alignment` has 3×3 R; `len(keypoints_3d) == len(frames_used)`.
- [ ] **Step 2: Run** the suite — Expected: new tests fail.
- [ ] **Step 3: Implement**: memoise the reconstruct stage (first call's views reused for the second call); pass `{"reconstruct": cached}` (plus test stages) to both runs; character output in `out_dir/character`; read alignment and keypoints from their results; `locate`; on success add `performer` and re-validate/write `scene.json`; `WARNINGS["performer"]` = the Global Constraints sentence. `main()` prints like the other entry points and prints warnings to stderr.
- [ ] **Step 4: Run** the suite — Expected: OK.
- [ ] **Step 5: Commit** `"Run scene and character stage 1 on one reconstruction"`

### Task 3: Placement math for Unreal

**Files:**
- Create: `unreal/ClappeReal/Content/Python/clappereal/combined_math.py` (pure Python, no `unreal` import)
- Modify: `clappereal/naming.py` (`combined_run_names(video_path, now) -> CombinedRunNames` with `take, folder, level, sequence` like `scene_run_names` but suffix `_combined`)
- Test: `unreal/ClappeReal/Content/Python/tests/test_combined_math.py`, `tests/test_naming.py`

**Interfaces:**
- Produces:
  - `target(scene: dict) -> tuple[tuple, float, int, bool]`: (position cm in Unreal axes, facing yaw degrees in Unreal, frame, found). From `scene["performer"]` via `scene_math.to_unreal` / `to_unreal_dir`; fallback from `scene["camera"]["frames"][0]`: 3 m along the flattened camera forward, z 0, facing back toward the camera, frame 0, found False.
  - `facing_yaw(right_minus_left: tuple) -> float`: Unreal-space yaw (degrees) of forward = cross(right − left, up) with up = (0, 0, 1).
  - `place_actor(target_xy, target_yaw, anim_feet_xy, anim_yaw) -> tuple[float, float, float]`: actor (x, y, yaw) so that the animation's feet midpoint and facing at that frame (sampled with the actor at the origin, yaw 0) land on the target.
- [ ] **Step 1: Write the failing tests**
  - `test_target_from_performer`: performer position [1, 2, 0], facing [0, 1, 0] → position (200, 100, 0), yaw 0 (world +y is Unreal +x).
  - `test_target_fallback_in_front_of_camera`: no performer, camera at [0, 0, 1.8] forward [0, 1, 0.1] → position (300, 0, 0), yaw 180, found False.
  - `test_facing_yaw`: right − left = (0, 1, 0) → 0; (−1, 0, 0) → 90.
  - `test_place_actor_compensates_animation_facing`: anim feet (10, 0), anim yaw 90, target (500, 200) yaw 0 → actor yaw −90 (mod 360) and rotating (10, 0) by −90 then adding the actor position gives (500, 200).
  - `test_combined_run_names`: folder ends `_combined`, level `MAP_<stem>_combined`.
- [ ] **Step 2: Run** `"C:/Users/Alkan/Epic Games/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe" -m unittest discover -s unreal/ClappeReal/Content/Python/tests` — Expected: new tests fail.
- [ ] **Step 3: Implement** the three functions and the names.
- [ ] **Step 4: Run** — Expected: OK.
- [ ] **Step 5: Commit** `"Placement math and names for the combined level"`

### Task 4: Build the combined level in Unreal

**Files:**
- Create: `unreal/ClappeReal/Content/Python/clappereal/combined_import.py`
- Modify: `clappereal/character_import.py` (`_after_face` calls `self._build(face_anim, text)`; default `_build` = today's `build_level` call), `clappereal/scene_import.py` (`build` returns `(sequence, film_camera)` or a new `build_into` used by both; keep `run_request` output unchanged), `init_unreal.py` (route `"combined"` key → `combined_import.run_request` before the `"character"` check)

**Interfaces:**
- Consumes: Task 3 functions; `CharacterBuild`; `scene_import` helpers.
- Produces: request keys `video, combined (stage-1 result.json path), time`; result adds `level, sequence, placed: {"found": bool, "frame": int, "x","y","yaw"}, cover_unreal (png path or null)`.

- [ ] **Step 1**: `CombinedBuild(CharacterBuild)`: `start` reads the combined result, sets `request["character"]`/`["result"]` for the parent, loads `scene.json`, uses `combined_run_names` for level/sequence (parent keeps character asset names).
- [ ] **Step 2**: `_build`: build Sequence 1's level and sequence; spawn body + head as in `build_level`; sample the body animation at the target frame (`AnimPoseExtensions`, bones `foot_l`, `foot_r`, `thigh_l`, `thigh_r`, world space) → `place_actor`; set the body actor location (z 0) and yaw; add body/face animation tracks to the scene sequence; add an auto-play `LevelSequenceActor`; save. Fallback adds the Global Constraints warning.
- [ ] **Step 3**: cover: pilot `Film_Camera`, `LevelSequenceEditorBlueprintLibrary.open_level_sequence` + `set_current_time(frame)`, `AutomationLibrary.take_high_res_screenshot(1280, 720, <Saved run dir>/cover_unreal.png)`; wait with a slate tick callback up to 60 s, then eject, close, `_finish`. Timeout → warning `the cover image could not be taken`, still ok.
- [ ] **Step 4: Verify** the Unreal unit suite still passes; the editor run is Task 6.
- [ ] **Step 5: Commit** `"Build the combined level and its cover in Unreal"`

### Task 5: The command and the cover image

**Files:**
- Create: `scripts/run-scene.ps1`, `scene/clappereal_scene/cover.py` (`compose(film_bgr, unreal_bgr, height=438) -> ndarray`, CLI `python -m clappereal_scene.cover <video> <frame> <unreal_png> <out_jpg>`)
- Test: `scene/tests/test_cover.py`

- [ ] **Step 1: Failing tests**: `test_compose_side_by_side` (film 100×200, unreal 50×80 → output height 438, width = both scaled to 438 high, plus 8 px gap); `test_cli_writes_jpg` on a 3-frame synthetic video.
- [ ] **Step 2: Run** — fail. **Step 3: Implement.** **Step 4: Run** — OK.
- [ ] **Step 5**: `run-scene.ps1` from `run-sequence2.ps1`: stage 1 `python -m clappereal_scene.combined` into `Saved\ClappeReal\<stem>_<time>_combined`, request `{video, combined, time}`, editor, then if `cover_unreal` exists run the cover CLI to `<out>\cover.jpg`; print warnings, measurements, placed (found/fallback), level, sequence, cover path. Parse-check with the PowerShell parser.
- [ ] **Step 6: Commit** `"Add run-scene.ps1 and the cover image"`

### Task 6: Real run, docs

- [ ] Run `.\scripts\run-scene.ps1 -Video local\seraph_test.mp4` (Matrix test clip). Expected: exit 0, `performer` found, `cover.jpg` written; look at it: character on the floor near Seraph, facing like him.
- [ ] If placement/yaw is visibly wrong, fix with a test first (Task 1/3 tests), rerun.
- [ ] Save `cover.jpg` to `local/showcase/`; add a README/README.tr "Combined scene" section with the command and a screenshot in `assets/screenshots/` (film frame + Unreal, like the other screenshots), and a `docs/performance.md` row.
- [ ] Both suites green; commit `"Document the combined scene"`.
