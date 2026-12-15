# Sequence 1 · Video to scene: blockout environment and film camera — design

**Purpose**: game developers put their own character into the scene of a short film clip. Sequence 3 gives them the motion. Sequence 1 gives them the place: an editable, untextured blockout of the room (floor, walls, openings, big furniture), at real scale, plus the film camera (position, lens, motion), so that seen through that camera the blockout lines up with the film. A developer should be able to block out a level, stage the shot or rebuild it with their own art from this.

**Goals**

- One command turns a 3–5 s clip into an Unreal level with the blockout and an animated film camera, next to Sequence 3's output.
- Each part is a separate actor with a readable name (`floor`, `wall_back`, `table_0`, `window_0`), sized in centimetres, as a coarse box. Developers move, resize or replace them one by one.
- Geometry the camera sees is taken as seen. A partly seen object is completed within limits (half a table becomes a whole table). Everything added by completion is marked: `_estimated` in the actor name and the list of estimates in the scene file.
- Seen through the exported camera, every part lines up with the film (measured as in Checks).
- Run time is recorded like Sequence 3 (`runs.jsonl`, `docs/performance.md`).

**Non-goals (this version)**: textures, materials, lighting match, small props (bowls, cups), detailed meshes, outdoor scenes, fast or handheld camera, more than one shot per clip, placing the Sequence 3 character into the room (next step, see Open), web platform.

**Anti-goals (failure even if it runs)**

- Geometry where the camera never looked (behind or beside the camera). SpatialLM did this in the spike (a wall in front of the camera); Sequence 1 must never.
- Invented objects (the spike's SpatialLM "sofa" and "carpet"). An object exists only if it was found in the image.
- A blockout that looks fine from above but doesn't sit on the furniture from the film camera.
- Unmarked guesses: a developer must be able to tell seen from estimated.

**Constraints**: Windows 11, RTX 3060 Laptop 6 GB, 16 GB RAM, UE 5.9. Models run outside Unreal and never while the editor holds the GPU. Only permissive model licenses (Apache 2.0 / MIT); the clip stays under `/local/` and out of git. Interior scenes with a static or slow camera, as agreed.

## Approaches

| Approach | Result in the spike (Seraph clip, Dec 14) | Trade-off |
| --- | --- | --- |
| A · MapAnything + SpatialLM (layout model) | Camera and back wall right; objects wrong: tables oversized and shifted, invented sofa/carpet, missed both benches, wall panels read as a window, a wall in front of the camera. Category prompts didn't help. | One model gives everything, but it is trained on full room scans, not one-sided film views. Llama 3.2 license. |
| **B · MapAnything + our own planes + image segmentation (chosen)** | Floor, back wall, both benches and the table in the right place and size (bench 45–53 cm, table 86 cm, camera 1.13 m up); lines up from the film camera in Unreal. About 1.5 min. | We own the rules (planes, completion). Every part comes from something seen. All Apache 2.0. |
| C · MapAnything + planes only, no recognition | Not run; planes alone don't separate a bench from the floor or name it. | Simplest, but no object names and objects merge into each other. |

The user chose to try A first, then switched to B after seeing A's result.

## Design

### Pipeline

Two stages, like Sequence 3's split between work and scene:

1. **Reconstruct (outside Unreal, Python venv)** — `clappereal_scene` package, command `python -m clappereal_scene <video> <out_dir>`:
   1. **Shot check**: find hard cuts (frame difference). Use the longest shot; record the frames used. The Seraph clip has a cut at frame 3.
   2. **Frames**: 12 frames spread evenly over the shot (spike value; parameter).
   3. **Cameras + depth**: MapAnything (`facebook/map-anything-apache`) gives per-frame camera pose, intrinsics and a metric 3D point map with confidence. Low-confidence 20 % dropped.
   4. **Gravity and floor**: horizontal surfaces from point normals; the floor is the lowest dense horizontal layer (≥ 2 % of horizontal points), fitted with RANSAC; world becomes z-up with the floor at z = 0, then turned so the main wall is axis-aligned. The origin is the floor point straight below the first used camera, so the camera starts at (0, 0, height). Later steps (Sequence 3 character placement) share this frame. If no floor is found the run fails with a clear message (no silent camera-height guess).
   5. **Walls**: vertical planes with enough support, far side first. Each wall's extent is clipped to what was seen (x range, height up to the highest seen point). A wall is kept only if it lies in front of the cameras (never behind or beside them).
   6. **Openings**: windows and doors found in the image (step 7), projected onto their wall, become separate thin boxes `window_0`, `door_0` on that wall. No boolean cuts: separate boxes are easier to edit.
   7. **Objects**: Grounding DINO (`IDEA-Research/grounding-dino-base`) finds a fixed list of furniture names per frame (`table, bench, chair, stool, sofa, bed, cabinet, shelf, door, window`); SAM 2.1 (`facebook/sam2.1-hiera-large`) cuts each mask. A `person` mask is cut out of every object mask (Seraph's legs leaked into the bench in the spike). Masks are eroded; their 3D points from all frames merge per object (same label, plan centres < 1 m); 6–94 percentile bounds give the seen box.
   8. **Completion rules** (each one recorded in `estimated`):
      - furniture stands on the floor: box extended down to z = 0;
      - if the seen depth is less than the class minimum (table 0.6 m, bench 0.35 m, chair 0.4 m, stool 0.3 m, others 0.3 m), extend away from the camera to that minimum;
      - never extend into a wall or past the camera; never grow a side that was seen;
      - boxes stay axis-aligned with the main wall (yaw from the wall), which fits interiors.
   9. **Output**: `scene.json` (below), `points.ply` and `overlay.jpg` (boxes drawn over 4 frames) for checking.
2. **Build (inside Unreal, editor Python)** — `clappereal/scene_import.py`, run by `scripts/run-sequence1.ps1` the same way Sequence 3 runs: new level `MAP_<clip>_scene` in the run folder; each box a Static Mesh Actor (engine cube, scaled) in folder `Blockout`; the CineCamera `Film_Camera` with filmback 36 mm wide and the measured focal length, keyed at the used frames in `LS_<clip>_scene` with a camera cut track and interpolated between keys (a static or slow camera is assumed; more frames is a parameter, not a default). The sequence uses the video's frame rate and starts at video frame 0, and keys sit at their original video frame numbers, so the Media Plate needs no offset and Sequence 3's sequence shares the same timeline; the source video on a Media Plate like Sequence 3. Coordinates: scene (x right, y forward, z up, metres) → Unreal (X = y, Y = x, Z = z, × 100).

`run-sequence1.ps1 -Video <clip>` runs stage 1 then opens the editor for stage 2, mirroring `run-sequence3.ps1`. A Sequence 1 run stands alone: it doesn't need a Sequence 3 run of the same clip. It gets its own run folder (`Content/ClappeReal/<clip>_<date>_scene/`, outputs in `Saved/ClappeReal/<run>/`) and its own line in `runs.jsonl` with `"kind": "scene"`.

### scene.json (version 1)

```json
{
  "version": 1,
  "clip": {"video": "...", "fps": 23.976, "frames_used": [4, 17, ...], "shot": [4, 143]},
  "units": "m", "axes": "x right, y forward, z up; floor z=0",
  "parts": [
    {"name": "table_0", "kind": "object", "label": "table",
     "center": [2.48, 3.40, 0.43], "size": [0.66, 1.05, 0.86], "yaw_deg": 0,
     "seen_in_frames": 10, "estimated": ["down to floor"]}
  ],
  "camera": {"sensor_width_mm": 36, "frames": [{"frame": 4, "position": [...], "forward": [...], "up": [...], "focal_mm": 31.1}]},
  "checks": {"floor_found": true, "reprojection": {"table_0": 0.81}}
}
```

`kind` is `floor`, `wall`, `opening` or `object`.

### Checks

- **Unit tests (no GPU)**: floor choice, wall clipping, completion rules, merge rule, coordinate conversion, scene.json schema, on small synthetic point sets.
- **Alignment score (the acceptance gate)**:
  - objects and openings: in each frame where the part was found, project its box through the camera and take the IoU of the projected silhouette with the part's mask (person cut out). Score = median over frames. Pass ≥ 0.5.
  - floor and walls: no mask; score = median distance of the plane's supporting points to the fitted box face. Pass ≤ 5 cm. Also the floor–back-wall contact line, projected, must lie within 10 px (at 1280 px width) of the image line where the floor meets the wall, checked by eye in `overlay.jpg` for the reference clip only.
  - Stored in `checks`; a failing part is flagged in the run summary but still built.
- **Seraph clip as the reference run**: floor, back wall, two benches, table, and one window (the real paper window at the top right from about frame 70; the grid panels on the back wall are not windows). All pass; nothing behind the camera; stage 1 in under 3 minutes on this laptop, counting model loading but not the first-run download. Models load once and stay in one process. The editor stage is timed separately like Sequence 3.

### Setup

A `uv` venv with Python 3.12, torch with CUDA 12.6, MapAnything from its repo, transformers ≥ 4.56, open3d, opencv. Models download to the Hugging Face cache on first run (~6 GB in total). Lives in `scene/` (pyproject + lock), its tests in `scene/tests`.

## Decided in the conversation

- Output style A: blockout boxes, seen geometry as seen, partial objects completed within limits, nothing behind the camera (for now).
- Estimated parts marked; scale from metric depth; film camera exported.
- Interiors, static or slow camera first.
- Approach B after the A spike.

## My calls (check these)

- Separate opening boxes instead of cutting holes in walls.
- Fixed furniture name list; small props ignored.
- Longest shot only when a clip has cuts.
- Reconstruction as a separate Python package outside Unreal, built into the scene by editor Python like Sequence 3.
- Run fails if no floor is found instead of guessing.

## Left to the builder

Thresholds (RANSAC distances, erosion size, confidence percentile) can be tuned against the Seraph clip; package internals and file split; how `run-sequence1.ps1` passes paths to the editor (reuse Sequence 3's request-file route).

## Open (after this version)

- Placing the Sequence 3 character in the room: needs the person's feet on the floor from the point map; then the character and blockout share one level. Also lets the character height cross-check the scale.
- Side walls and ceiling when barely seen; outdoor scenes; moving cameras.
