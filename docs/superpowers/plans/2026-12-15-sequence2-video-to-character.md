# Sequence 2 · Video to character Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command turns a clip into an Unreal level with a gray character sized to the performer, playing the body motion (Sequence 3) and the face motion, next to the source video.

**Architecture:**
- **Stage 1** (`scene/` venv) measures segment lengths with MapAnything, the person mask and a 2D pose model, and writes `character.json`.
- **Stage 2** (editor Python):
  - makes a sized copy of `SKM_UEFN_Body`;
  - runs Sequence 3's body solve and retargets onto both the mannequin and the sized copy;
  - runs a face-only pass;
  - builds the character (sized body + gray head) in a level sequence next to the video, and writes the checks.
- `scripts/run-sequence2.ps1` chains the two, like `run-sequence1.ps1`.

**Tech Stack:**
- Python 3.12 (`scene/.venv`, uv-locked): numpy, opencv, transformers (ViTPose), MapAnything, Grounding DINO + SAM 2.1.
- UE 5.9 editor Python (embedded 3.13): MetaHuman Animator scripting and the MetaHuman Body Tracker plugin.
- PowerShell 5.1.

**Spec:** `docs/superpowers/specs/2026-12-15-sequence2-video-to-character-design.md`

## Global Constraints

- **Hardware:** Windows 11, RTX 3060 Laptop 6 GB, 16 GB RAM, UE 5.9 with the MetaHuman Body Tracker plugin.
- **Models:**
  - Models run outside Unreal and never while the editor holds the GPU.
  - Only permissive model licenses (Apache 2.0 / MIT); no SMPL / SMPL-X based models.
- **Clips:** the clip stays under `/local/` and out of git; the user's own full-body clip is not committed either.
- **Skeletons:**
  - The body stays on `SKEL_UEFN_Mannequin` and the face on `Face_Archetype_Skeleton`.
  - No bone renames, added or removed bones. Only reference-pose bone translations change.
- **Segment names:** `thigh`, `shin`, `upper_arm`, `forearm`, `spine`, `neck_head`, `shoulder_width`, `hip_width`.
- **Trust rule:**
  - A segment is trusted when measured in ≥ 3 frames and its interquartile range is < 15% of its median length.
  - A left/right pair is averaged when both are trusted and within 10% of each other; otherwise the side with the smaller spread is used for both.
  - Untrusted segments keep the mannequin's length and are listed with a reason.
  - "Visible" is per segment: both end keypoints trusted in the same frame.
- **Checks:**
  - **Segment trust:** `thigh`, `shin`, `spine` all trusted; otherwise the mannequin proportions are kept, with a warning.
  - **Height:** `height_m` in [1.40, 2.10]; otherwise sizing is not applied, with a warning.
  - **Symmetry:** every trusted pair within 10%.
  - **Foot contact:**
    - The floor is root Z = 0.
    - A foot is planted when, on the mannequin animation, it is the lower foot and its world speed is < 20 cm/s.
    - On those frames the sized `ball_l` / `ball_r` must be no farther from Z = 0 than the mannequin's, by median, with a 1 cm tolerance.
  - **Face:** values on ≥ half of the frames; otherwise the face is left still and the result says why.
  - **Run time:** stage 1 < 180 s; the full run < 10 min.
- **Failure:**
  - No person found: stage 1 stops with a clear message and the editor is not started.
  - A partly untrusted measurement still finishes.
  - A face that is not visible gives a body-only result that says so.
- **Accuracy:** on the user's full-body clip, if its real height is given, `height_m` within 5% of it.
- **Repo rules:**
  - The repo is English; only `README.tr.md` is Turkish.
  - Commit by path. Never commit `unreal/ClappeRealV1/Config/DefaultEngine.ini`.
  - Showcase images go to `local/showcase/`.
- **Tests:**
  - Stage 1: `scene/.venv/Scripts/python.exe -m unittest discover -s scene/tests`.
  - Unreal-side pure code: `"C:/Users/Alkan/Epic Games/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe" -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests`.

**Rulings made in this plan** (the spec is ambiguous or silent):

| # | Ruling | Why |
| --- | --- | --- |
| R1 | `height_m` is the standing height of the skeleton actually built: mannequin height 1.68 m plus the summed changes of `thigh`, `shin`, `spine` and `neck_head`. An untrusted segment contributes no change. | The spec's "unmeasured segments … scaled with the measured ones" contradicts its own rule that untrusted segments keep the mannequin's length. The failure rule and the anti-goal win. |
| R2 | Keypoints are found on MapAnything's returned `image` (same resolution as `pts`), not on the original frame. | Lifting then needs no rescaling. |
| R3 | `spine` = keypoint distance from mid-hip to mid-shoulder. `neck_head` = mid-shoulder to the nose. The bone side spreads each over its chain in proportion (`spine_01..05`; `neck_01, neck_02, head`). | COCO keypoints have no neck joint. |

## Review Focus

1. **The performer leaves the frame part-way** (Seraph's legs after about frame 72). Expected: legs untrusted, arms and spine measured, run finishes. Task 2: `test_legs_out_of_frame_keep_mannequin_legs`.
2. **A second person is in the frame.** Expected: only the largest person region is measured. Task 3: `test_two_people_measures_the_larger`.
3. **A keypoint falls on the background** (depth bleeding at a limb edge). Expected: dropped, i.e. a keypoint outside the person mask or with < 5 person pixels of valid depth in its window doesn't count. Task 2: `test_keypoint_on_background_is_dropped`.
4. **The face is never visible.** Expected: body-only result with the reason. Task 4: `test_face_check_below_half_leaves_face_still`.
5. **An absurd measurement** (a depth spike giving a 1.5 m thigh). Expected: the height check rejects sizing and the mannequin is kept. Task 3: `test_absurd_height_warns_and_keeps_mannequin`; Task 4: `test_unsized_character_has_no_bone_scales`.

---

### Task 1: Find how to set reference-pose bone lengths from editor Python (in-editor check)

No product code; this decides the route Task 5 implements.

**Files:**
- Modify: `docs/api-notes.md` (new section "Sequence 2 bone sizing")

- [ ] **Step 1:** Start the editor on `unreal/ClappeRealV1/ClappeRealV1.uproject` and wait for MCP on 127.0.0.1:8000. Duplicate `/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body` to `/Game/ClappeReal/V2Spike/SKM_Sized_Test`.
- [ ] **Step 2:** Try, in this order, to lengthen `calf_l`'s reference-pose local translation by 10% with the skin following:
  1. `unreal.SkeletonModifier` (`set_skeletal_mesh`, `set_bone_transform`, `commit_skeleton_to_skeletal_mesh`);
  2. Geometry Script skeletal-mesh functions;
  3. the Mesh Resizing plugin.
- [ ] **Step 3:** Verify:
  - On the copy, `unreal.AnimPoseExtensions.get_reference_pose` shows the `calf_l` translation length going from 40.2 to 44.2 cm.
  - Still 64 bones with the same names. Record the skeleton the copy uses; it must retarget with the default retargeter.
  - Export `/Game/ClappeReal/seraph_test_20261214_182425/PERF_seraph_test` onto the copy (`export_body=True`). Expected: 143 frames.
  - Also record the reference-pose lengths needed for Task 2's `MANNEQUIN_M`: every `BONE_CHAINS` bone, plus the distances pelvis → mid-upperarm and mid-upperarm → head.
- [ ] **Step 4:** Write the working route to `docs/api-notes.md`: the call, its exact signatures, and whether it needs its own skeleton asset. Add the mannequin lengths. If no route works, record "uniform scale fallback" (actor scale = height ratio); Task 5 then implements that as a ledgered ruling.
- [ ] **Step 5:** Close only the editor PID this task started. Commit: `git add -- docs/api-notes.md && git commit -m "Record how to resize mannequin bones from editor Python" -- docs/api-notes.md`.

### Task 2: Segment measurement math (stage 1, pure)

**Files:**
- Create: `scene/clappereal_scene/character.py`
- Test: `scene/tests/test_character.py`

**Interfaces:**
- Produces:
  - `KEYPOINTS: list[str]`: the 17 COCO names in COCO order.
  - `SEGMENTS`:
    - Limbs map to their left and right keypoint pairs: `thigh` hip→knee, `shin` knee→ankle, `upper_arm` shoulder→elbow, `forearm` elbow→wrist.
    - `shoulder_width` is left↔right shoulder; `hip_width` is left↔right hip.
    - `spine` and `neck_head` follow R3.
  - `lift(kp_xy (17,2), kp_conf (17,), pts (H,W,3), valid (H,W) bool, person (H,W) bool, min_conf=0.5, window=5) -> (17,3)`:
    - NaN where confidence < `min_conf`, the keypoint is outside `person`, or < 5 window pixels are `person & valid`.
    - Otherwise the median of those pixels' `pts`.
  - `frame_lengths(kp3d (17,3)) -> dict[str, list[float]]`: `[left, right]` for limb pairs, one value otherwise, NaN where an end is missing.
  - `measure(per_frame: list[dict]) -> dict[str, dict]`:
    - Each segment gets `{"length_m", "frames", "spread", "used", "reason"}`; `spread` is the IQR divided by the median.
    - Applies the trust and symmetry rules.
    - Reasons are `"seen in N frames"` or `"spread NN%"`.
  - `MANNEQUIN_M: dict[str, float]`: the mannequin's segment lengths in metres, from Task 1's api-notes.
  - `height_m(segments, mannequin_height_m=1.68) -> float`: per R1.

- [ ] **Step 1: Write the failing tests:**
  - **`test_lift_takes_median_of_person_pixels`:** `pts` has z=2 on the person and z=5 off it; a centre keypoint gives z=2.0.
  - **`test_keypoint_on_background_is_dropped`:** a keypoint outside `person` gives NaN; so does one with < 5 valid person pixels in its window.
  - **`test_low_confidence_keypoint_is_dropped`:** conf 0.3 gives NaN.
  - **`test_frame_lengths_measures_each_side`:** hip (0,0,0) and knee (0,0,0.45) give `frame_lengths(...)["thigh"][0] == 0.45`.
  - **`test_trusted_segment_takes_median`:** 5 frames with both sides 0.44–0.46 give `used` True and `length_m` 0.45 ± 0.005.
  - **`test_two_frames_are_not_enough`:** `used` False, with reason `"seen in 2 frames"`.
  - **`test_wide_spread_is_not_trusted`:** [0.30, 0.45, 0.60, 0.35, 0.55] gives `used` False, with a reason starting `"spread"`.
  - **`test_asymmetric_pair_uses_steadier_side`:** left [0.40, 0.41, 0.40] and right [0.48, 0.47, 0.60] give `length_m` ≈ 0.40 and `used` True.
  - **`test_legs_out_of_frame_keep_mannequin_legs`:**
    - Knees and ankles are NaN in every frame.
    - Expected: `thigh` and `shin` are `used` False and `upper_arm` is `used` True.
    - Expected: `height_m` = 1.68 + only the `spine`/`neck_head` change.
  - **`test_height_follows_measured_segments`:** thigh 0.05 m longer than `MANNEQUIN_M["thigh"]`, all else at the mannequin's lengths, gives 1.73 ± 0.001.
- [ ] **Step 2:** Run the stage-1 suite. Expected: FAIL (ImportError `clappereal_scene.character`).
- [ ] **Step 3:** Implement `character.py`.
- [ ] **Step 4:** Run. Expected: all pass (62 + 10).
- [ ] **Step 5:** Commit both files by path: "Measure body segments from lifted keypoints".

### Task 3: Pose model, stage-1 character run and CLI

**Files:**
- Modify: `scene/clappereal_scene/models.py` (add `PoseFinder`)
- Modify: `scene/clappereal_scene/character.py` (add `run`, `NoPersonError`, and a `__main__` block)
- Create: `scene/clappereal_scene/character_overlay.py`
- Modify: `scene/pyproject.toml` and `scene/uv.lock` only if a dependency is missing (expect none: ViTPose ships in `transformers`)
- Modify: `docs/api-notes.md` ("Sequence 2 models": checkpoint, license)
- Test: `scene/tests/test_character_run.py`

**Interfaces:**
- Consumes:
  - `shots.video_info`, `frame_differences`, `find_cuts`, `longest_shot`, `pick_frames` and `read_frames`;
  - `models.reconstruct(images)`, which returns per view `pts`, `mask` and `image` (RGB, same size as `pts`);
  - `models.Segmenter().find(image_rgb, [])`, whose list includes `("person", 1.0, union_mask)`;
  - Task 2's functions.
- Produces:
  - **`PoseFinder(device="cuda")`:** `.find(image_rgb, box_xyxy) -> (kp_xy (17,2), kp_conf (17,))` with `usyd-community/vitpose-base-simple`. Confirm the Apache-2.0 license on its model card before first use, and record it.
  - **`character.run(video, out_dir, frames=12, stages=None) -> dict`:**
    - Writes `character.json` (the spec's format plus `"sized": bool`), `character_overlay.jpg` and `result.json`.
    - `result.json` has `{"ok", "error", "character", "timings_s", "total_s", "warnings"}`.
    - `timings_s` keys: `shot`, `reconstruct`, `segment`, `pose`, `measure`, `write`.
  - **`stages` keys:** `"reconstruct"`, `"segmenter"` (factory) and `"pose"` (factory), mirroring `pipeline._stages`.
  - **The performer:** per frame, the largest connected component of the person mask (`cv2.connectedComponents`); the pose box is its bbox.
  - **No person in any frame:** raise `NoPersonError("No person found: the performer must be visible in the clip")`. Then `ok` is False and there is no `character.json`.
  - **`sized`:** False when segment trust or height fails. Warnings name the failed checks: `"trust"`, `"height"`, `"symmetry"`.
  - **CLI:** `python -m clappereal_scene.character <video> <out_dir> [--frames 12]`. It prints `ok <path> in <s> s (…)`, or `ClappeReal: <error>` with exit 1, like Sequence 1's `__main__`.

- [ ] **Step 1: Write the failing tests**, with fakes as in `test_pipeline.py`: a 6-frame synthetic video, a fake reconstruct (a standing stick figure at 3 m), a fake segmenter (its mask) and a fake pose (its 17 keypoints).
  - **`test_standing_figure_writes_character_json`:**
    - `ok` True; thigh `used` and within 0.01 of the figure's;
    - 3 `frames_used`; overlay exists;
    - the `timings_s` keys as listed.
  - **`test_two_people_measures_the_larger`:** a smaller second figure with 0.9 m thighs; the thigh is the larger figure's.
  - **`test_no_person_fails_clearly`:** `ok` False, `error` starts `"No person found"`, no `character.json`.
  - **`test_absurd_height_warns_and_keeps_mannequin`:** a 1.5 m thigh gives `"height"` in warnings and `sized` False.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `PoseFinder`, `run`, the overlay (keypoints and used lengths in cm, written via `imageio.imwrite`) and the CLI.
- [ ] **Step 4:** Run the suite. Expected: all pass.
- [ ] **Step 5: Real run** (editor closed). Run `scene/.venv/Scripts/python.exe -m clappereal_scene.character local/seraph_test.mp4 local/v2-run1`. Expected:
  - exit 0, under 180 s;
  - `upper_arm` and `spine` used; legs may be unused, with reasons.

  Copy the overlay to `local/showcase/v2-seraph-measure.jpg` and look at it. Write the numbers into the ledger.
- [ ] **Step 6:** Commit the code, tests and api-notes by path: "Measure the performer from the clip: pose model, character.json, CLI".

### Task 4: Unreal-side sizing and check math (pure)

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/character_math.py`
- Modify: `unreal/ClappeRealV1/Content/Python/clappereal/naming.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_character_math.py`, extend `tests/test_naming.py`

**Interfaces:**
- Produces:
  - **`BONE_CHAINS: dict[str, tuple[str, ...]]`:**
    - `thigh` → `calf_l`, `calf_r`; `shin` → `foot_l`, `foot_r`.
    - `upper_arm` → `lowerarm_l`, `lowerarm_r`; `forearm` → `hand_l`, `hand_r`.
    - `spine` → `spine_01`…`spine_05`; `neck_head` → `neck_01`, `neck_02`, `head`.
    - `shoulder_width` → `clavicle_l`, `clavicle_r`; `hip_width` → `thigh_l`, `thigh_r`.
  - **`bone_scales(character: dict, mannequin_m: dict) -> dict[str, float]`:** bone → measured/mannequin factor, for used segments only. It returns `{}` when `character["sized"]` is False.
  - **`planted(foot_z, foot_xy, other_z, fps, max_speed=20.0) -> list[bool]`:**
    - Inputs are in cm and per frame.
    - Planted means the lower foot (z ≤ other_z) with a speed < `max_speed` cm/s.
    - Speed is a central difference, one-sided at the edges.
  - **`contact_check(mannequin_z, sized_z, planted_mask, tolerance=1.0) -> dict`:**
    - Returns `{"ok", "mannequin_cm", "sized_cm", "frames"}`, from medians of |z| over planted frames.
    - With no planted frames, `ok` is True and `frames` is 0.
  - **`face_check(frames_with_values: int, frame_count: int) -> dict`:** returns `{"ok", "reason"}`, where ok means `2 * frames_with_values >= frame_count`.
  - **`naming.character_run_names(video_path, now) -> CharacterRunNames`:**
    - `take` = `<stem>_<yyyyMMdd_HHmmss>_character` and `folder`.
    - `capture_data` (`CD_`), `performance` (`PERF_`), `face_performance` (`PERF_face_`) and `sized_mesh` (`SKM_sized_`).
    - `body_animation` (`A_`), `mannequin_animation` (`A_mannequin_`) and `face_animation` (`A_face_`).
    - `sequence` (`LS_`) and `level` (`MAP_`).
- Pure Python (`math`, lists), no numpy. The embedded test interpreter runs it.

- [ ] **Step 1: Write the failing tests:**
  - **`test_bone_scales_only_for_used_segments`:** thigh used at 0.442 vs 0.402 gives `calf_l` ≈ 1.0995; forearm unused gives no `hand_l` key.
  - **`test_unsized_character_has_no_bone_scales`:** `sized` False gives `{}`.
  - **`test_planted_needs_lower_and_slow`:**
    - A still lower foot is planted.
    - The same foot at 50 cm/s is not.
    - A still foot above the other is not.
  - **`test_contact_check_passes_when_no_worse`:** 3.0 vs 3.5 cm is ok; 3.0 vs 5.0 cm is not ok.
  - **`test_face_check_below_half_leaves_face_still`:** 60/143 is not ok, with a reason containing "60 of 143"; 124/143 is ok.
  - **`test_character_run_names`:** `"C:/x/My Clip.mp4"` at 2026-12-15 09:30:00 gives take `My_Clip_20261215_093000_character` and a `sized_mesh` ending `/SKM_sized_My_Clip`.
- [ ] **Step 2:** Run the embedded-Python suite. Expected: FAIL (ImportError).
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: all pass (39 + 6).
- [ ] **Step 5:** Commit by path: "Sizing and contact math for the Sequence 2 character".

### Task 5: Build the character in Unreal

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/character_import.py`
- Modify: `unreal/ClappeRealV1/Content/Python/clappereal/pipeline.py`:
  - add an optional `on_done: Callable[[dict], None] | None = None` to `Runner.__init__` and `run()`;
  - call it from `_finish` with the result, instead of quitting, when it is set;
  - Sequence 3 behaviour is unchanged when it is None.
- Modify: `unreal/ClappeRealV1/Content/Python/init_unreal.py` (a request with a `"character"` key routes to `character_import.run_request`)
- Modify: `unreal/ClappeRealV1/Content/Python/clappereal/sequence.py` only if a second skeletal-mesh track needs a helper; `build_comparison_scene` must keep working for Sequence 3.

**Interfaces:**
- Consumes:
  - Task 1's route;
  - Task 4's functions and names;
  - Sequence 3's `pipeline.Runner`;
  - Task 3's `character.json`.
- Produces:
  - **`character_import.run_request(request: dict, quit_when_done: bool)`:** the request is `{"video", "character", "result", "time"}`.
  - **Result file:** `Saved/ClappeReal/<take>/result.json` with:
    - `ok`, `error`, `level`, `sequence`, `sized_mesh`, `animations`;
    - `checks`: `{"trust", "height", "symmetry", "contact", "face"}`, each `{"ok", ...}`;
    - `warnings`, `timings_s`, `total_s`.
  - **Run log:** a line appended to `runs.jsonl`, as Sequence 3 does.
  - `unreal` is imported lazily, as in `scene_import`, so the unit suite stays import-safe.

- [ ] **Step 1: Implement `character_import`:**
  1. Read `character.json`.
  2. Make the sized mesh copy with `bone_scales` through Task 1's route, or the uniform fallback.
  3. Run Sequence 3's `Runner` with `target_mesh_path` = the sized mesh and `on_done` continuing the build.
  4. Export the body a second time onto `SKM_UEFN_Body` (`mannequin_animation`).
  5. **Face pass:**
     - duplicate the performance to `face_performance`;
     - set `face_tracking=True` and `body_tracking=False`, then `start_pipeline(True)`;
     - wait on the slate tick until `is_processing()` is False;
     - export with `export_face=True` onto `/MetaHumanBodyTracker/SMPLFN/Face/SKM_UEFN_Head_FaceMesh`.
  6. Count the frames with values (frames where any `CTRL_expressions_*` curve has a key) and run `face_check`. If it fails, drop the face track.
  7. **Contact:**
     - sample world Z of `ball_l` / `ball_r` per frame on both body animations (`AnimPoseExtensions.get_anim_pose_at_frame`, world space);
     - run `planted` on the mannequin animation, then `contact_check` per foot. Both feet must pass.
  8. **Level:**
     - the sized body as a SkeletalMeshActor, with `MI_UEFN_Headless` on its head material slot;
     - the gray head attached to the body's `head` with leader pose;
     - both animations in the level sequence, and the source video on a MediaPlate as in Sequence 3;
     - a TextRenderActor beside the character listing used segments (`Height 1.78 m · thigh 44 cm · …`).
  9. Write the result.
- [ ] **Step 2:** Run the embedded-Python unit suite. Expected: still all pass.
- [ ] **Step 3: In-editor check on Seraph.**
  - Use `local/v2-run1/character.json`.
  - Write `Saved/ClappeReal/request.json` and start the editor.
  - Expected: `ok` True, `checks.contact.ok` and `checks.face.ok` True; the gray character plays next to the video, its face moving.
  - Take two high-res screenshots (frames 20 and 100; Windows paths; wait on `is_task_done()`) to `local/showcase/v2-seraph-character-*.png` and look at them.
- [ ] **Step 4:** Commit by path: "Build the sized, face-animated character in Unreal".

### Task 6: One command, docs, and the acceptance runs

**Files:**
- Create: `scripts/run-sequence2.ps1` (UTF-8 with BOM, CRLF, `-LiteralPath` throughout, as `run-sequence1.ps1`)
- Modify: `README.md`, `README.tr.md` (Sequence 2 subsection: what it does, the command, what is estimated, status), `docs/performance.md` (Sequence 2 section)

**Interfaces:**
- Consumes: Task 3's CLI and Task 5's request format.

- [ ] **Step 1:** Write `run-sequence2.ps1 -Video <clip> [-Engine <path>]`:
  1. Refuse if the editor is running.
  2. Make the stem and time as `run-sequence1.ps1` does.
  3. Run stage 1 into `Saved/ClappeReal/<stem>_<time>_character/` under `$ErrorActionPreference = "Continue"`.
  4. On failure, print stage 1's error and exit 1.
  5. Write `request.json` with `video`, `character`, `result` and `time`.
  6. Start the editor with `-Wait` and print the final result line.
- [ ] **Step 2: Failure path.** Run it on a clip without a person. Use `local/v3-nofloor.mp4` if it has none; otherwise write a 3 s clip of the empty wall from Seraph's frames to `local/v2-noperson.mp4`. Expected: `ClappeReal: No person found…`, exit 1, editor not started.
- [ ] **Step 3: Seraph acceptance.** Run `run-sequence2.ps1 -Video local/seraph_test.mp4`. Expected:
  - exit 0; stage 1 < 180 s; full run < 10 min;
  - arms and spine trusted; legs reported;
  - contact ok, face ok.
- [ ] **Step 4: Full-body acceptance** on the user's clip in `local/`. This is the plan's one allowed stop: ask the user for the file name and the performer's height if they are not given by then. Expected: all eight segments trusted, `height_m` within 5% of the given height, contact ok.
- [ ] **Step 5:** Record both runs in `docs/performance.md`. Write the README/README.tr Sequence 2 sections with honest status lines, as Sequence 1's were.
- [ ] **Step 6:** Commit by path in two commits: "One command for Sequence 2" and "Document Sequence 2".
