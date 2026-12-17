# ClappeReal for Unity: design

## Intent

ClappeReal turns a short film clip into an editable scene for game developers: the room as gray boxes, a gray
character sized to the performer and moving as they move, the film camera, and a cover image (film frame next to the
same frame in the engine). Today the result exists only in Unreal, and the body motion comes from Unreal's MetaHuman
Body Tracker.

This project brings the same result to **Unity developers who do not have Unreal installed**. The body motion therefore
has to come from stage 1 itself, written to an engine-neutral file, so that Unity builds the animation on its own. The
same file is meant to feed the later Blender version.

## Goals

- A Unity package with a **Tools ▸ ClappeReal** menu: *Whole scene from video...*, *Set up stage 1...*,
  *Settings...*. One run produces, in a new Unity scene:
  - the room from `scene.json` as gray boxes (floor, walls, openings, objects), as in Unreal's Sequence 1;
  - a gray humanoid character sized from `character.json`, standing where the performer stands, playing the motion
    from the new `motion.json`;
  - `Film_Camera` following the clip's camera, with the clip's field of view;
  - `cover.jpg`: film frame | the same frame rendered in Unity;
  - a summary window (measurements, warnings, timings), like the Unreal plugin's.
- A new stage-1 step, **body motion**, using SAM 3D Body (Meta, 2025): every frame of the clip gives a full-body pose
  (Momentum Human Rig, MHR), smoothed over time and written to `motion.json`.
- `motion.json` is engine-neutral: per frame, the root position in the scene's world and each humanoid bone's
  rotation, using Unity's humanoid bone names (Hips, Spine, Chest, Neck, Head, LeftUpperArm, ...), which Blender can map
  as well.

## Non-goals (this version)

- Face animation and fingers (MHR gives hands; fingers come later).
- Room-only or character-only menu entries (the Unreal plugin has them; Unity starts with the whole scene).
- Changing the Unreal path: Unreal keeps the MetaHuman Body Tracker. Stage 1 writes `motion.json` only when asked.
- Blender (next project; it reuses `motion.json`).
- Textures, materials beyond flat gray.

## Anti-goals

- Requiring Unreal, or any non-commercial model or body model (e.g. SMPL) anywhere in the Unity path.
- Breaking the Unreal path or its 101 + 85 tests.
- Committing film clips or frames.

## Constraints

- Windows, a 6 GB GPU, 16 GB RAM (this machine); Unity 6000.7 (installed).
- SAM 3D Body checkpoints are gated on Hugging Face: the user requests access once and logs in (`hf auth login`);
  setup must say so plainly. License: SAM License (allows commercial use).
- The official SAM 3D Body demo uses Detectron2 (ViTDet) for people and MoGe2 for the field of view. Both are avoided:
  stage 1 already finds the performer and the camera intrinsics.
- GPU memory: MapAnything (about 4.7 GB peak) must be unloaded before SAM 3D Body loads; the two never share the GPU.
- Stage 1 stays one `uv` project in `scene/`; the new dependency is added there.

## Approaches considered

1. **SAM 3D Body per frame, smoothed (chosen).** Full-body pose including feet, robust to film shots, commercial-use
   license. Risk: speed and memory on 6 GB, and Windows install, not yet measured.
2. **GVHMR / WHAM.** Best temporal quality and world trajectory, but built on SMPL, whose license forbids commercial
   use: unacceptable for a tool handed to game developers.
3. **IK on stage 1's 17 lifted keypoints.** No new model, but depth is noisy and head, hands and ankles get no
   rotation: jittery, crude motion.

The user picked 1 ("SAM 3D Body ile gidelim").

## Design

### Stage 1: body motion

- New module `clappereal_scene/motion.py` and an entry point `python -m clappereal_scene.motion` (and a flag on the
  combined run, `--motion`, used by Unity).
- Input: the video, plus what the combined run already has: camera poses and intrinsics from MapAnything for the
  analysed frames, the floor, and the performer.
- Every frame (not only the 12 analysed ones) gets a performer box. The builder chooses how (person detection per
  frame with the existing Grounding DINO, keeping the box that best overlaps the previous one, or SAM2 propagation),
  measured for speed.
- SAM 3D Body runs per frame on that box with the clip's intrinsics (no MoGe2). Output per frame: MHR joint rotations
  and the pelvis position in camera space.
- Camera poses for frames between analysed ones are interpolated the same way `Film_Camera` is in Unreal.
- The pelvis is moved into the scene's world; feet are kept on the floor (z = 0) where the model drifts.
- Temporal smoothing removes jitter (the builder picks the filter; SAM-Body4D's training-free smoothing is the
  reference).
- MHR bones are mapped to humanoid bones (rotations re-expressed for a T-pose humanoid). Frames where the performer
  is not found are left out and listed; a warning reports how many.

### `motion.json`, version 1

```
{ "version": 1, "fps": 24.0, "frame_count": 144,
  "units": "m", "axes": <same as scene.json: x right, y forward, z up>,
  "rest": "T-pose, facing +y",
  "bones": ["Hips", "Spine", "Chest", "Neck", "Head", "LeftUpperLeg", ...],
  "frames": [ { "frame": 0, "root": [x, y, z], "rotations": [[w, x, y, z], ...] }, ... ],
  "missing_frames": [ ... ], "warnings": [ ... ] }
```

Rotations are local, relative to the rest pose, as quaternions, in scene axes. The exact bone list is the builder's
call within Unity's `HumanBodyBones` (body only).

### Unity package

- A UPM package in `unity/com.clappereal.unity`, installed with Package Manager ▸ *Add package from git URL*
  (`https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity`), plus a sample project
  `unity/ClappeRealSample` used for testing.
- Settings in `ProjectSettings/ClappeReal.json` (folder of the ClappeReal clone; same meaning as the Unreal plugin).
- **Run:** stage 1 runs as a child process beside the open editor (Unity does not need the GPU while it waits), behind
  a cancelable progress bar; Cancel kills the process tree. No restart mode: Unity's idle GPU use is small. Low RAM
  can still make stage 1 fail (the Unreal measurements); a failure shows a dialog with the log's last lines.
- **Build:** converts scene axes (z up, right-handed) to Unity's (y up, left-handed), creates
  `Assets/ClappeReal/<clip>_<date>/` with the scene, the room boxes, the character, an `AnimationClip`
  (humanoid, built from `motion.json` with `HumanPoseHandler`), an `Animator` with that clip, and `Film_Camera` with an
  animated transform and field of view.
- **Character:** a CC0 rigged humanoid mannequin shipped in the package (gray material), set up as a Humanoid avatar,
  its bones scaled to `character.json`'s measured lengths.
- **Cover:** render `Film_Camera` at the cover frame to a PNG; stage 1's existing `clappereal_scene.cover` composes
  `cover.jpg`.
- Tests: Unity Test Framework edit-mode tests for the pure parts (JSON parsing, axis conversion, sizing math); Python
  unit tests for `motion.py`'s pure parts (mapping, smoothing, grounding).

## First step: measure before building

Before anything else, a spike on this machine: install SAM 3D Body in `scene/`'s environment on Windows, run it on
`local/seraph_test.mp4`, and record GPU memory, time per frame and how the pose looks (overlay images in
`local/showcase/`). If it does not fit in 6 GB or cannot install on Windows, stop and come back to the user.

### Decisions after the builder check (designer's calls unless marked)

- **Spike pass/fail.** Fits = runs on the 6 GB card with any of fp16, the smaller ViT-H backbone, or a lower input
  size; CPU offload does not count. If SAM 3D Body needs another torch or Python than `scene/`, it gets its own `uv`
  environment run as a separate process: stage 1 already passes files between steps. Speed (user's call): the motion
  step may take up to 10 minutes for a 6-second clip on this machine; if every frame is slower than that, it runs on
  every 2nd frame and interpolates the rest.
- **Frames covered.** `motion.json` covers the same frames as the camera: the longest shot (`clip.shot`), numbered in
  clip frames, like Unreal's sequence. Frames outside the shot are not listed as missing; frames inside it where the
  performer is not found are.
- **Render pipelines.** The package supports Built-in and URP (gray material picked per pipeline, cover rendered with
  `Camera.Render` into a RenderTexture). HDRP is a non-goal for this version; on HDRP the build warns and the cover is
  skipped.
- **Acceptance.** The motion step is done when (a) the gray character projected through `Film_Camera` lines up with
  the performer in the overlay images (by eye, saved to `local/showcase/`), and (b) on `seraph_test.mp4` the projected
  2D joints stay within 10% of the performer's box height of ViTPose's joints on at least 80% of frames. The finished
  feature runs on seraph_test and the three film clips (Bane, Dune, Parasite), as Unreal did.
- **Settings.** Unity has its own `ClappeReal.json` with `folder` only (no run modes: Unity always runs beside the
  editor). *Set up stage 1...* runs `uv sync` like the Unreal plugin and then explains the one-time Hugging Face
  access request and `hf auth login`; it does not log in for the user.

## Left to the builder

- Per-frame performer boxes, the smoothing filter, the CC0 mannequin asset (license must be CC0), the exact bone list,
  how the progress bar reads stage 1's progress, package folder layout.
