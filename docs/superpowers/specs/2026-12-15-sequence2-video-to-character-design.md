# Sequence 2 · Video to character: the performer's proportions and face motion — design

**Purpose**: Sequence 3 puts the motion of the person in a clip onto a fixed, 168 cm UE mannequin. When the real performer is taller, shorter or built differently, feet slide or float and hands miss what they reach for, and the face doesn't move at all. Sequence 2 gives game developers a character that has **the performer's proportions** and **the performer's face motion**, still untextured and on Unreal's standard skeletons, so that they can swap in their own character later without anything breaking.

This follows the user's decision of 2026-12-14: ClappeReal delivers motion and layout, not likeness. "Character" here means body proportions and face animation, not the performer's look.

**Goals**

- One command turns a 3–5 s clip into an Unreal level with a gray character that is sized to the performer, plays the body motion (as in Sequence 3), plays the face motion, and plays next to the source video.
- **Body proportions**: the performer's height and the lengths of the main body segments are measured from the clip in metres. The character's skeleton gets those lengths: thigh, shin, upper arm, forearm, spine (pelvis to neck), neck to head, shoulder width and hip width. Height follows from the segments.
- **Face**: brows, eyes, cheeks, mouth and jaw move like the performer's, on the standard MetaHuman face controls (`CTRL_expressions_*`). Face motion is exported as its own animation, so a developer can put it on any MetaHuman-compatible face.
- **Standard skeletons**: the body stays on `SKEL_UEFN_Mannequin` (same bone names as Manny) and the face on `Face_Archetype_Skeleton`. Only the bone lengths of the body's reference pose change.
- The measurements are written to a file (`character.json`) and the level shows them, so developers can reuse them with their own characters.
- Run time is recorded like Sequence 3 and Sequence 1 (`runs.jsonl`, `docs/performance.md`).

**Non-goals (this version)**: textures, hair, clothing, a face or head that looks like the performer, body weight and build (girth, belly, muscle), fingers, more than one person, placing the character into Sequence 1's room (see Open), web platform.

**Anti-goals (failure even if it runs)**

- A sized character whose feet slide or float more than the Sequence 3 mannequin does on the same clip. Sizing exists to improve contact; it must never make it worse.
- Proportions that are not human: left and right limbs of very different length, or a segment that jumps between runs of the same clip. A wrong measurement is worse than none: if a measurement can't be trusted, the character keeps the mannequin's length for that segment, and says so.
- Bone renames, added or removed bones: developers' retargeting must keep working.
- A frozen or twitching face presented as a result. If the face is not visible enough, the run says so and leaves the face still, rather than inventing motion.

**Constraints**: Windows 11, RTX 3060 Laptop 6 GB, 16 GB RAM, UE 5.9 with the MetaHuman Body Tracker plugin (Fab). As in Sequence 1, models run outside Unreal and never while the editor holds the GPU. Only permissive model licenses (Apache 2.0 / MIT); SMPL / SMPL-X based models are ruled out by their non-commercial license. The clip stays under `/local/` and out of git.

## What the spike found (2026-12-15, Seraph clip, in-editor)

- **The body tracker solves the performer's body shape but does not give it out.** It fits SMPL-FN shape parameters (`Betas`, 10 values) and can infer body height (`auto_body_height`). The shape sits in an opaque, non-scriptable property (`AdditionalBodyTrackerData`), `body_height` stays at its 180 cm default after processing, and an animation exported onto the performer skeleton (`SKM_SMPLFN`) has exactly the reference bone lengths (thigh 40.2 cm, forearm 26.0 cm, …). So the plugin can't be our measurement.
- **Mono face tracking works on a wide shot.** The same performance asset with `face_tracking=True`, `body_tracking=False` processed in about 10 s. Exported with `export_face=True` it gives 260 face control curves, 116 of which move (brows, blinks, squints, cheeks), with values on about 124 of 143 frames (gaps where the face is turned away). No MetaHuman Identity was needed.
- **The plugin ships a gray, untextured head** on the face skeleton: `/MetaHumanBodyTracker/SMPLFN/Face/SKM_UEFN_Head_FaceMesh` (skeleton `Face_Archetype_Skeleton`, the same as the face animation), plus `BP_MHA_UEFN_Preview`, which puts that head on `SKM_UEFN_Body`.

## Approaches

| Approach | Trade-off |
| --- | --- |
| A · Everything from the MetaHuman plugins (shape from the body tracker, face from MetaHuman Animator) | Chosen first by the user. The face part works (spike). The body part can't: the plugin keeps the shape to itself. |
| B · Our own body model outside Unreal (SMPL-X fit with expressions) | Gives shape and face from one model, but SMPL-X is non-commercial, and setup is heavy. |
| C · Measure the performer ourselves and size the mannequin | Simple and license-clean. Gives segment lengths, not build or weight. |

**Chosen (by the user, with the spike as the deciding step)**: **face from A, body from C.** The user picked A with a spike and agreed in advance that the body moves to C if the plugin doesn't give the measurement out; the spike showed it doesn't.

## Design

### Pipeline

Two stages, as in Sequence 1:

1. **Measure (outside Unreal, the existing `scene/` venv)**. A new command, `python -m clappereal_scene.character <video> <out_dir>`, reuses Sequence 1's building blocks: the shot finder, MapAnything (metric depth and cameras) and the person mask (Grounding DINO + SAM 2.1 already return a `person` mask). Steps:
   1. Pick frames across the shot (as Sequence 1 does) and run MapAnything on them.
   2. Find 2D body keypoints of the performer in each frame with a permissively licensed pose model (for example ViTPose, Apache 2.0, available in `transformers`). Keypoints outside the person mask, or with low confidence, are dropped.
   3. Lift each keypoint to 3D with that frame's metric point map (median depth in a small window inside the person mask).
   4. For every segment, take its 3D length in every frame where both ends are trusted, and keep the median. A segment is trusted when it was measured in at least 3 frames and its spread (interquartile range) is under 15% of its length; otherwise it is left out (the mannequin's length is kept) and listed as such.
   5. Left and right of the same segment are averaged when both are trusted and within 10% of each other; otherwise the side with the smaller spread is used for both.
   6. Write `character.json` (format below) and `character_overlay.jpg` (the keypoints and segment lengths drawn on a frame, kept in the run folder like Sequence 1's overlay).
2. **Build (inside Unreal, editor Python)**, started by the same `request.json` mechanism:
   1. Make a copy of `SKM_UEFN_Body` for this run whose reference pose has the measured segment lengths. Bone names, hierarchy and count are unchanged; only reference-pose bone translations along the segment change, and the skin follows the bones.
   2. Run Sequence 3's body solve, then retarget the body animation onto the sized copy with the default retargeter (as Sequence 3 does onto `SKM_UEFN_Body`).
   3. After the body solve, run a second, face-only pass on a copy of the same performance asset (`face_tracking=True`, `body_tracking=False`, as in the spike, about 10 s) and export the face animation onto `Face_Archetype_Skeleton`. Sequence 3's body solve code is not changed; both animations come from the same footage and frame range, so they share timing. *(Builder's call, recorded here.)*
   4. Build the character from the sized body and the gray head, play both animations, and put it in a level sequence next to the source video, as Sequence 3 does. The body's own head is hidden with the plugin's headless material (`MI_UEFN_Headless`), as `BP_MHA_UEFN_Preview` does; no bones or geometry are removed. The gray head follows the body with leader-pose on the body's `head` bone, so it moves with the sized neck. *(Builder's call, recorded here.)*

One command, `scripts/run-sequence2.ps1 -Video <clip>`, runs stage 1, then the editor, like `run-sequence1.ps1`. Sequence 3's `run-sequence3.ps1` keeps working unchanged.

### `character.json`

```json
{
  "version": 1,
  "clip": {"video": "C:/…/seraph.mp4", "fps": 23.976, "frame_count": 144, "frames_used": [4, 16, …]},
  "height_m": 1.78,
  "segments": {
    "thigh": {"length_m": 0.44, "frames": 9, "spread": 0.06, "used": true},
    "forearm": {"length_m": null, "frames": 2, "spread": null, "used": false, "reason": "seen in 2 frames"}
  },
  "face": {"frames_with_values": 124, "frame_count": 143}
}
```

Segment names: `thigh`, `shin`, `upper_arm`, `forearm`, `spine`, `neck_head`, `shoulder_width`, `hip_width`. `height_m` is the standing height the measured segments imply on the mannequin's proportions (unmeasured segments at the mannequin's lengths, scaled with the measured ones as a whole).

### Checks (pass/fail written into the result, like Sequence 3 and Sequence 1)

| Check | Pass |
| --- | --- |
| Segment trust | At least `thigh`, `shin` and `spine` are trusted (`used: true`). Otherwise the run still finishes with the mannequin's proportions and a warning. |
| Height | `height_m` between 1.40 and 2.10. Outside that range the sizing is not applied, with a warning. |
| Symmetry | Every trusted left/right pair within 10%. |
| Foot contact | The floor is the animation's ground, root Z = 0 (Sequence 3 exports onto the root bone with Z 0). A foot counts as planted on a frame when, on the Sequence 3 mannequin's animation, it is the lower foot and its world speed is under 20 cm/s. On those frames the sized character's foot (`ball_l` / `ball_r`) must be no farther from Z = 0 than the mannequin's, by median over the frames, with a 1 cm tolerance. Sequence 3 has no plant detection; this check adds it. *(Builder's call, recorded here.)* |
| Face | Values on at least half of the frames; otherwise the face is left still and the result says why. |
| Run time | Stage 1 under 180 s; full run under 10 min on this laptop (Sequence 3 alone is about 6 min). |

### Acceptance clips (decided by the user)

- **Seraph** (`local/seraph_test.mp4`, the Sequence 3/Sequence 1 clip): the performer sits, then stands and walks toward the camera; his legs leave the frame after about frame 72. It must run to the end, with arms and spine measured; legs may come out untrusted, and the result must say so.
- **A full-body clip** supplied by the user under `local/`: the performer stands and is visible head to toe. Every listed segment should come out trusted. If the user gives the performer's real height, `height_m` must be within 5% of it (an accuracy check on top of the plausibility checks above).

Neither clip is committed (the film clip is copyrighted; the user's own clip stays private unless they say otherwise).

### Failure behaviour

- No person found: stage 1 stops with a clear message and the editor is not started (as Sequence 1 does when there is no floor).
- "Visible" is judged per segment, not per frame: a segment needs both of its end keypoints trusted in the same frame. A performer whose legs leave the frame still gives arm and spine lengths.
- Measurement partly untrusted: the run finishes; untrusted segments keep the mannequin's length and are listed in the result and in `character.json`.
- Face not visible: the run finishes with body only and says so.

## Open / left to the builder

- **How to change bone lengths in the reference pose from editor Python** is the main unknown. Candidate routes, to be settled by the plan's first task (a short in-editor check): the Skeletal Mesh Editor / Skeletal Mesh Modeling Tools edit-skeleton functions, Geometry Script skeletal-mesh functions, or the Mesh Resizing plugin. If none can do it from Python, fall back to uniform scaling of the whole mannequin to the measured height (logged as a ruling and in the result).
- The pose model and its exact checkpoint (permissive license required); how many frames to use (Sequence 1 uses 12).
- Where in `clappereal_scene` the new modules go, and how much of Sequence 1's pipeline code to share.
- Next step after Sequence 2: place the sized character into Sequence 1's room (the scene's floor and camera), so motion, character and environment come out as one level.
