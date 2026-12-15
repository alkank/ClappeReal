# Sequence 1 Video to Scene Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command (`scripts/run-sequence1.ps1 -Video <clip>`) turns a 3–5 s interior clip into an Unreal level with a labelled, metric blockout (floor, walls, openings, furniture) and the animated film camera.

**Architecture:** Stage 1 is a Python package `clappereal_scene` in `scene/` (own uv venv, GPU models) that writes `scene.json`. Stage 2 is editor Python in the Sequence 3 project (`clappereal/scene_import.py`) that builds the level from `scene.json`, started through Sequence 3's request-file route. Pure geometry lives in small numpy modules with unit tests; GPU model calls are thin wrappers covered by the reference run.

**Tech Stack:** Python 3.12, uv, torch 2.14 + CUDA 12.6, MapAnything (`facebook/map-anything-apache`, repo commit `b9e220c`), transformers ≥ 4.56 (Grounding DINO `IDEA-Research/grounding-dino-base`, SAM 2.1 `facebook/sam2.1-hiera-large`), open3d, opencv-python, numpy; UE 5.9 editor Python; PowerShell 5.1.

**Spec:** `docs/superpowers/specs/2026-12-14-sequence1-video-to-scene-design.md`. Throwaway spike code to learn from (gitignored): `local/v3-spike/scripts/{video_to_points,blockout,overlay,to_unreal,ue_build}.py`.

## Global Constraints

- Windows 11, RTX 3060 Laptop 6 GB, 16 GB RAM, UE 5.9. Stage 1 never runs while `UnrealEditor` is running.
- Only Apache 2.0 / MIT models. No SpatialLM.
- Clips stay under `/local/`; never commit a clip, generated Unreal content, or `unreal/ClappeRealV1/Config/DefaultEngine.ini` (it carries an editor-added token). Commit by path.
- Repo language English; only `README.tr.md` is Turkish (keep it in step with `README.md`).
- Scene file units metres, axes x right, y forward, z up, floor z = 0, origin = floor point below the first used camera.
- Unreal conversion: X = y·100, Y = x·100, Z = z·100 (cm).
- Never place geometry behind or beside the cameras; never invent objects; every completion is listed in the part's `estimated`.
- Acceptance: objects/openings median silhouette IoU ≥ 0.5; floor/walls median plane residual ≤ 0.05 m; stage 1 < 180 s on this laptop including model loading, excluding first download.
- Image files are read/written with `np.fromfile`+`cv2.imdecode` / `cv2.imencode`+`tofile` (Unicode paths).
- Unit tests need no GPU and no Unreal; they use `unittest` like Sequence 3.

## Review Focus

1. **No floor visible** → stage 1 exits 1 with "No floor found …"; `result.json` has `ok: false`; `run-sequence1.ps1` prints the error and never opens the editor. (Task 7 test, Task 9 step 2)
2. **No furniture found** → floor and walls are still built, `parts` has no `object` entries, no crash. (Task 4 `test_merge_empty`, Task 7 test)
3. **Object seen in one frame with a tiny mask** (< 30 points) → dropped, not a degenerate box. (Task 4 test)
4. **Video path with spaces or Turkish characters** (`C:\klipler\sahne ğüş.mp4`) → frames read and written. (Task 1 test)
5. **Clip with a cut** (Seraph: a close-up in the first frames) → only the longest shot is used; `clip.shot` reports it. (Task 1 test, Task 7 reference run)

---

### Task 1: Package skeleton, environment, shot detection

**Files:**
- Create: `scene/pyproject.toml`, `scene/README.md`, `scene/clappereal_scene/__init__.py`, `scene/clappereal_scene/shots.py`, `scene/clappereal_scene/imageio.py`
- Test: `scene/tests/test_shots.py`
- Modify: `.gitignore` (add `/scene/out/`; `.venv/` is already ignored)

**Interfaces:**
- Produces: `frame_differences(video: str) -> np.ndarray` (mean absolute grey difference of consecutive frames downscaled to 64×36, length total−1); `find_cuts(diffs: np.ndarray, factor: float = 6.0, minimum: float = 30.0) -> list[int]` (first frame of each new shot: `i+1` where `diffs[i] > max(minimum, factor*median(diffs))`); `longest_shot(cuts: list[int], total: int) -> tuple[int, int]` (inclusive; ties → earliest); `pick_frames(start: int, end: int, count: int) -> list[int]` (rounded linspace, unique, increasing); `read_frames(video: str, frames: list[int]) -> list[np.ndarray]` (BGR); `imread(path) / imwrite(path, img)` Unicode-safe.

- [ ] **Step 1: pyproject.** Project `clappereal-scene`, `requires-python = ">=3.12,<3.13"`, deps `numpy`, `opencv-python`, `open3d`, `transformers>=4.56`, `torch`, `torchvision`, `mapanything @ git+https://github.com/facebookresearch/map-anything@b9e220c`. Torch from `https://download.pytorch.org/whl/cu126` via `[tool.uv.sources]` + an explicit `[[tool.uv.index]]`. `scene/README.md`: setup (`uv venv -p 3.12 scene/.venv && uv pip install -p scene/.venv -e scene`), first run downloads ~6 GB of models to the Hugging Face cache, and the test command.
- [ ] **Step 2: Write failing tests** in `test_shots.py`:
  - `find_cuts(np.array([1,1,80,1,1,1.]))` → `[3]`; flat diffs → `[]`.
  - `longest_shot([3], 144)` → `(3, 143)`; `longest_shot([], 10)` → `(0, 9)`; `longest_shot([5, 100], 120)` → `(5, 99)`.
  - `pick_frames(4, 143, 12)`: length 12, first 4, last 143, strictly increasing; `pick_frames(0, 5, 12)` → `[0, 1, 2, 3, 4, 5]`.
  - Unicode: write a 3-frame synthetic video with `cv2.VideoWriter` into a temp dir named `sahne ğüş`, then `read_frames(path, [0, 2])` returns 2 arrays; `imwrite`/`imread` round-trip in that dir.
- [ ] **Step 3:** Run `scene\.venv\Scripts\python -m unittest discover -s scene/tests` → FAIL (import error).
- [ ] **Step 4:** Implement `shots.py` and `imageio.py`. If `cv2.VideoCapture` can't open a non-ASCII path, `read_frames` copies the video to a temp ASCII path first.
- [ ] **Step 5:** Run the tests → PASS.
- [ ] **Step 6:** Commit: `git add -- scene .gitignore && git commit -m "Add the Sequence 1 scene package with shot detection" -- scene .gitignore`

### Task 2: World frame (floor, gravity, yaw, origin)

**Files:**
- Create: `scene/clappereal_scene/geometry.py`
- Test: `scene/tests/test_geometry.py`

**Interfaces:**
- Produces:
  - `class NoFloorError(RuntimeError)`
  - `floor_plane(points: np.ndarray, normals: np.ndarray) -> tuple[np.ndarray, float]` — input in the first camera's OpenCV frame (y down). Horizontal = `|n_y| > 0.9`; histogram of their y in 5 cm bins; dense = count ≥ max(150, 0.02·len); pick the dense bin with the largest y; SVD plane fit on points within ±5 cm of it; returns a unit normal pointing up (n_y < 0) and d with `n·p + d = 0`. Raises `NoFloorError("No floor found: the floor must be visible in the clip")` when there are < 300 horizontal points or no dense bin.
  - `ransac_plane(points, threshold: float, iterations: int = 2000, seed: int = 0) -> tuple[np.ndarray, float, np.ndarray]` (normal, d, inlier mask), numpy only.
  - `@dataclass Alignment: R: np.ndarray (3×3); t: np.ndarray (3,)` with `apply(p) = p @ R.T + t`.
  - `world_alignment(points, normals, first_camera_center: np.ndarray) -> Alignment` — z = floor normal; x = cross([0,0,1], z) normalised; then yaw so the largest vertical plane (RANSAC, 5 cm, on points with `|n·z| < 0.2`) has its normal along ±y; then shift x/y so the first camera centre maps to (0, 0, h).
  - `@dataclass CameraPose: frame: int; position: np.ndarray; rotation: np.ndarray (world_from_cam, OpenCV axes); fx, fy, cx, cy: float; width, height: int`
  - `camera_in_world(cam2world: np.ndarray, K: np.ndarray, size_hw: tuple[int, int], frame: int, a: Alignment) -> CameraPose`

- [ ] **Step 1: Failing tests.** Use a synthetic room in OpenCV camera coordinates: camera at the origin, y down. The floor is at y = 1.13 (x ∈ [−2, 3], z ∈ [1, 4.2]). A bench top is at y = 0.68 and the back wall at z = 4.2. Normals are given exactly. The room is yawed by 10° about the vertical.
  - `floor_plane` returns n ≈ (0, −1, 0) (within 1°) and the floor at distance 1.13 ± 0.01.
  - after `world_alignment`: floor points |z| < 0.01; bench top z = 0.45 ± 0.01; camera centre → (0, 0, 1.13) ± 0.01; back wall points have std(y) < 0.01 and mean y > 0.
  - only wall points (no horizontal) → `NoFloorError`.
  - `camera_in_world`: identity cam2world → position (0, 0, 1.13), `rotation @ [0,0,1]` horizontal and pointing to +y within 1°.
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement `geometry.py` (numpy only).
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `scene/clappereal_scene/geometry.py scene/tests/test_geometry.py`: "Add floor, gravity and origin alignment".

### Task 3: Walls, floor part and openings

**Files:**
- Create: `scene/clappereal_scene/walls.py`
- Test: `scene/tests/test_walls.py`

**Interfaces:**
- Consumes: `ransac_plane`, `CameraPose` (Task 2).
- Produces:
  - `@dataclass Part: name: str; kind: str ("floor"|"wall"|"opening"|"object"); label: str; center: np.ndarray; size: np.ndarray; yaw_deg: float = 0.0; seen_in_frames: int = 0; estimated: list[str] = field(default_factory=list)` — defined here, reused by Tasks 4–6.
  - `fit_walls(points: np.ndarray, normals: np.ndarray, cameras: list[CameraPose], max_walls: int = 3, min_share: float = 0.05) -> list[Part]` — repeated RANSAC (5 cm) on vertical points. Keep a plane only if its normal is within 10° of ±x or ±y and it has ≥ `min_share` of the vertical points. Reject it unless it lies in front of every camera: `dot(plane_point − cam.position, cam forward) > 0.3`. Extent: 1–99 percentile along the wall; height = 99th percentile z; thickness 0.1 m, placed on the far side. Names: `wall_back` (normal ≈ ±y, positive y), or `wall_left` / `wall_right` by x sign. Kind `wall`.
  - `floor_part(points: np.ndarray, walls: list[Part]) -> Part` — x/y 1–99 percentile of floor points (|z| < 0.05), y clipped at the back wall; thickness 0.02 m, top at z = 0.
  - `opening_part(points: np.ndarray, label: str, index: int, walls: list[Part]) -> Part | None` — nearest wall within 0.3 m of the points' median; centre/size from 6–94 percentiles projected on the wall; thickness 0.05 m; name `f"{label}_{index}"`, kind `opening`; `None` if no wall is near.

- [ ] **Step 1: Failing tests:**
  - A back wall at y = 4.2, x ∈ [−1.6, 3.4], z ∈ [0, 2.7] gives one `wall_back`: centre x 0.9 ± 0.05, size x 5.0 ± 0.1, size z 2.7 ± 0.05.
  - Adding a plane at y = −1 (behind the camera at the origin looking +y) still gives exactly one wall.
  - Window points on that wall at x ∈ [2.6, 3.3], z ∈ [1.3, 2.2] give `window_0` with centre ≈ (2.95, 4.2, 1.75), kind `opening`.
  - Window points 1 m away from any wall give `None`.
  - `floor_part` y max ≤ 4.2.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit: "Fit walls, floor and openings from seen points".

### Task 4: Objects (merge, seen box, completion)

**Files:**
- Create: `scene/clappereal_scene/objects.py`
- Test: `scene/tests/test_objects.py`

**Interfaces:**
- Consumes: `Part` (Task 3).
- Produces:
  - `MIN_DEPTH = {"table": 0.6, "bench": 0.35, "chair": 0.4, "stool": 0.3}`, default 0.3.
  - `@dataclass Detection: label: str; score: float; frame: int; points: np.ndarray`
  - `merge_detections(dets: list[Detection], radius: float = 1.0, min_points: int = 30) -> list[dict]` — highest score first. Same label and plan-centre distance < radius → merge. Result dicts are `{"label", "points", "frames": set}`. Objects under `min_points` after merging are dropped.
  - `seen_box(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]` — 6 / 94 percentiles.
  - `complete_box(lo, hi, label: str, camera_y: float, walls: list[Part]) -> tuple[np.ndarray, np.ndarray, list[str]]`:
    - if `lo.z > 0.02`, set `lo.z = 0` and record "down to floor";
    - if the depth (y) is under the minimum depth, extend on the side away from the camera and record `f"depth to {need} m"`;
    - clamp that side at the near face of `wall_back`;
    - never move a seen face toward the box centre.
  - `object_parts(objects: list[dict], camera_y: float, walls: list[Part]) -> list[Part]` — names `f"{label}_{i}"`, kind `object`, `seen_in_frames = len(frames)`.

- [ ] **Step 1: Failing tests:**
  - two `bench` detections 0.3 m apart (40 points each) → one object with 2 frames; a `table` 0.3 m away stays separate; `merge_detections([])` → `[]` (`test_merge_empty`); a detection with 10 points → dropped.
  - bench seen y ∈ [2.80, 2.90], z ∈ [0.20, 0.45], camera_y 0 → lo.z 0, hi.y 3.15 ± 0.001, `estimated == ["down to floor", "depth to 0.35 m"]`.
  - table seen y ∈ [2.9, 3.9] → no depth entry.
  - table seen y ∈ [3.9, 4.0] with the `wall_back` near face at 4.2 → hi.y ≤ 4.2.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5:** Commit: "Merge detections into furniture boxes and complete them".

### Task 5: Checks (alignment score)

**Files:**
- Create: `scene/clappereal_scene/checks.py`
- Test: `scene/tests/test_checks.py`

**Interfaces:**
- Consumes: `CameraPose` (Task 2), `Part` (Task 3).
- Produces:
  - `project(points: np.ndarray, cam: CameraPose) -> tuple[np.ndarray, np.ndarray]` (uv, in-front mask).
  - `box_silhouette(part: Part, cam: CameraPose) -> np.ndarray` — bool H×W at the camera's size; convex hull of the 8 projected corners; empty if any corner is behind the camera.
  - `iou(a: np.ndarray, b: np.ndarray) -> float` (0 when both are empty).
  - `plane_residual(points: np.ndarray, part: Part) -> float` — median distance to the part's relevant face plane (floor: top face; wall: the camera-facing face).
  - `score_parts(parts, masks: dict[str, dict[int, np.ndarray]], cameras, support: dict[str, np.ndarray]) -> dict[str, dict]` — per part `{"score": float, "metric": "iou"|"residual_m", "pass": bool}`. Thresholds from the spec: IoU ≥ 0.5, residual ≤ 0.05 m.

- [ ] **Step 1: Failing tests** (a 1 m cube 4 m in front of a 500×300 camera):
  - `iou(box_silhouette(p, cam), box_silhouette(p, cam)) == 1.0`;
  - shifting the part by half its width in x gives IoU in [0.25, 0.4];
  - a part behind the camera gives an empty silhouette;
  - points at y = 4.2 ± 0.01 against the `wall_back` face give a residual ≤ 0.011;
  - `score_parts` marks an object with IoU 0.3 as `pass: False`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement (`cv2.fillConvexPoly`). **Step 4:** PASS.
- [ ] **Step 5:** Commit: "Score each part against what the camera saw".

### Task 6: scene.json

**Files:**
- Create: `scene/clappereal_scene/scene_file.py`
- Test: `scene/tests/test_scene_file.py`

**Interfaces:**
- Consumes: `Part`, `CameraPose`.
- Produces:
  - `build_scene(clip: dict, parts: list[Part], cameras: list[CameraPose], checks: dict) -> dict`, exactly in the spec's version 1 shape:
    - each `camera.frames[i]` has `frame`, `position`, `forward = R@[0,0,1]`, `up = R@[0,−1,0]` and `focal_mm = fx·36/width`;
    - `camera.sensor_width_mm = 36`, `camera.sensor_height_mm = 36·height/width`.
  - `validate(scene: dict) -> list[str]` checks: version 1, unique names, kind is one of the four values, 3-vectors, positive sizes, ≥ 1 camera frame, frames increasing.
  - `write_scene(path, scene)` raises `ValueError` listing the problems if `validate` fails.

- [ ] **Step 1: Failing tests:** a built scene with one object and one camera (`fx` 447.7, width 518) validates to `[]` and has `focal_mm` 31.1 ± 0.1; duplicate names, kind `"blob"` and size 0 each produce one error; a JSON round-trip equals the dict.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS.
- [ ] **Step 5:** Commit: "Write and validate scene.json".

### Task 7: Models, pipeline, CLI and the reference run

**Files:**
- Create: `scene/clappereal_scene/models.py`, `scene/clappereal_scene/pipeline.py`, `scene/clappereal_scene/overlay.py`, `scene/clappereal_scene/__main__.py`
- Test: `scene/tests/test_pipeline.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `models.reconstruct(images: list[np.ndarray]) -> list[dict]` — MapAnything apache with the spike's settings: `memory_efficient_inference=True, minibatch_size=1, use_amp=True, amp_dtype="fp16", apply_mask=True, mask_edges=True, apply_confidence_mask=True, confidence_percentile=20`. Each dict holds `pts` (H×W×3, first-camera frame), `mask`, `cam2world`, `K` and `image` (RGB uint8 at model size).
  - `models.Segmenter(device="cuda")` with `find(image_rgb, names: list[str]) -> list[tuple[str, float, np.ndarray]]`:
    - Grounding DINO (box threshold 0.35, text threshold 0.3) plus SAM 2.1 masks;
    - `person` is always queried, and its masks are subtracted from every other mask;
    - masks are eroded 5×5;
    - free MapAnything from the GPU before loading the segmenter.
  - `FURNITURE = ["table", "bench", "chair", "stool", "sofa", "bed", "cabinet", "shelf"]`, `OPENINGS = ["door", "window"]`.
  - `pipeline.run(video: str, out_dir: str, frames: int = 12, stages=None) -> dict`:
    - writes `scene.json`, `points.ply`, `overlay.jpg` and `result.json` = `{"ok", "error", "scene", "timings_s", "total_s", "flagged": [names]}`;
    - timing laps: `shot, reconstruct, align, walls, objects, checks, write`;
    - `stages` lets tests inject fakes for `reconstruct` and `Segmenter`.
  - `python -m clappereal_scene <video> <out_dir> [--frames N]` → exit 0 / 1, printing the error or a one-line summary.

- [ ] **Step 1: Failing tests** (fakes, no GPU):
  - a fake `reconstruct` returning the Task 2 synthetic room as point maps, plus a fake segmenter returning one bench mask → `result["ok"]`, and the scene has `floor`, `wall_back` and `bench_0`;
  - a fake room with no floor → `ok: False`, the error starts with "No floor found", `result.json` is written and there is no `scene.json`;
  - a fake segmenter returning nothing → `ok: True` with no `object` parts.
- [ ] **Step 2:** FAIL. **Step 3:** Implement. Normals come from open3d `estimate_normals` (radius 0.1, 30 nearest neighbours) on a 3 cm voxel copy. **Step 4:** PASS.
- [ ] **Step 5: Reference run** (editor closed): `scene\.venv\Scripts\python -m clappereal_scene local\seraph_test.mp4 scene\out\seraph`. Expected:
  - exit 0, and `clip.shot` starts after the close-up (≤ frame 5);
  - parts include `floor`, `wall_back`, two `bench_*`, one `table_*` and one `window_*` (top right, from about frame 70);
  - every part passes, and no part has a centre with y < 0;
  - `total_s` < 180.

  Inspect `overlay.jpg`: the floor–back-wall line should be within about 10 px of the real one. If a threshold needs tuning, tune it and re-run the unit tests.
- [ ] **Step 6:** Commit: "Run the Sequence 1 reconstruction end to end".

### Task 8: Build the scene in Unreal

**Files:**
- Create: `unreal/ClappeRealV1/Content/Python/clappereal/scene_math.py`, `unreal/ClappeRealV1/Content/Python/clappereal/scene_import.py`
- Modify: `clappereal/naming.py`, `init_unreal.py`
- Test: `unreal/ClappeRealV1/Content/Python/tests/test_scene_math.py`, extend `tests/test_naming.py`

**Interfaces:**
- Consumes: `scene.json` (Task 6), `result.json` (Task 7), `stats.machine_info`, Sequence 3's `RESULT_FILE` / `RUNS_FILE` locations.
- Produces:
  - `naming.scene_run_names(video_path: str, now: datetime) -> SceneRunNames(take, folder, level, sequence)`: take `f"{stem}_{now:%Y%m%d_%H%M%S}_scene"`, folder `/Game/ClappeReal/<take>`, level `MAP_<stem>_scene`, sequence `LS_<stem>_scene`.
  - `scene_math.to_unreal(v) -> tuple[float, float, float]` (cm), `to_unreal_dir(v)` (unscaled), `part_transform(part: dict) -> tuple[tuple, tuple]` (location in cm, scale for the 100 cm engine cube), `actor_label(part: dict) -> str` (`name`, plus `_estimated` if `estimated` is non-empty).
  - `scene_import.run_request(request: dict, quit_when_done: bool)`. Request keys: `video`, `scene` (path to scene.json), `result` (path to the stage 1 result.json). It builds the level like `sequence.py`:
    - Sun, Sky_Light and Atmosphere; the parts in a `Blockout` folder;
    - `Film_Camera`: a CineCamera with a 36 mm filmback, focus disabled and the mean focal length;
    - `LS_<stem>_scene` at the video frame rate, from frame 0 to the clip's frame count, with transform keys at the used frame numbers and a camera cut track;
    - Media Plate `Source_Video` 2 m left of the floor's left edge, facing the camera, scale 3.

    Then it saves, writes `last_run.json` with `{ok, error, kind: "scene", level, sequence, flagged, timings_s (stage 1 laps + "build"), total_s, machine, finished_at}`, appends that to `runs.jsonl`, and quits if unattended.
  - `init_unreal.py`: a request with a `scene` key goes to `scene_import.run_request`; anything else runs Sequence 3 as today.

- [ ] **Step 1: Failing tests:**
  - `to_unreal([1, 2, 3])` → `(200.0, 100.0, 300.0)`;
  - `part_transform` of a 0.66×1.05×0.86 m part at (2.48, 3.40, 0.43) → location (340, 248, 43), scale (1.05, 0.66, 0.86);
  - `actor_label` adds `_estimated` only when `estimated` is non-empty;
  - `scene_run_names("C:/x/My Clip.mp4", datetime(2026,12,14,18,0,0)).level` ends with `/MAP_My_Clip_scene`.
- [ ] **Step 2:** Run `python -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests` → FAIL. **Step 3:** Implement. **Step 4:** PASS (all Sequence 3 tests still pass).
- [ ] **Step 5: In-editor check.** With the editor open, call `scene_import.run_request({...scene/out/seraph...}, False)` from `py`. Take a high-res screenshot through `Film_Camera` at frames 4 and 80 (`AutomationLibrary.take_high_res_screenshot(..., camera=...)`). Blend each with its video frame and confirm the benches and table sit on the furniture.
- [ ] **Step 6:** Commit by path (never `Config/DefaultEngine.ini`): "Build the Sequence 1 blockout level in Unreal".

### Task 9: One command, docs, performance

**Files:**
- Create: `scripts/run-sequence1.ps1` (UTF-8 with BOM, like `run-sequence3.ps1`)
- Modify: `README.md`, `README.tr.md`, `docs/performance.md`, `docs/api-notes.md`

**Interfaces:**
- Consumes: Task 7 CLI, Task 8 request route.
- Produces: `.\scripts\run-sequence1.ps1 -Video <clip> [-Frames 12] [-Engine <UE root>] [-Python <scene venv python>]`.

- [ ] **Step 1:** Write `run-sequence1.ps1`:
  1. Refuse if `UnrealEditor` is running (stage 1 needs the GPU).
  2. Use the out dir `unreal\ClappeRealV1\Saved\ClappeReal\<stem>_<yyyyMMdd_HHmmss>_scene` and run stage 1.
  3. On exit 1, print the error from `result.json` and stop.
  4. Otherwise write `request.json` (`video`, `scene`, `result`), delete `PackageRestoreData.json` and start the editor with `-Wait`.
  5. Read `last_run.json` and print the level, the sequence, the times and a warning per flagged part.
- [ ] **Step 2: Failure path:** run it on a clip with no visible floor (for example a close-up cut from `local/`) → a clear "No floor found" message, the editor never starts, exit 1.
- [ ] **Step 3: Full run** on `local\seraph_test.mp4` with the editor closed → exit 0, level and sequence printed; open them and play the sequence.
- [ ] **Step 4: Docs.**
  - `README.md` "How to run" gets a Sequence 1 subsection: what you get, `-Video`, a setup pointer to `scene/README.md`, interiors with a static camera, the not-behind-the-camera rule, and `_estimated`. The status line mentions Sequence 1. Mirror all of it in `README.tr.md`.
  - `docs/performance.md` gets a Sequence 1 row from `runs.jsonl` (stage 1 laps + build).
  - `docs/api-notes.md` gets MapAnything / DINO / SAM notes: transformers 5 loads SAM 2.1 from the video checkpoint with a harmless warning, and MapAnything must be freed before loading the segmenter on 6 GB.
- [ ] **Step 5:** Run both test suites → PASS. Commit by path: "Add the one-command Sequence 1 run and document it".
