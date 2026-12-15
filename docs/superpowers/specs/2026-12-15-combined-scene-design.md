# Combined scene: the room, the character and the film camera in one level

## Intent

The repo cover (`assets/ClappeReal-cover.png`) shows what ClappeReal is for: a film frame on the left and, on the right, the same shot as a gray Unreal scene with the gray character standing where the performer stands. Today the three sequences each make their own level: the room (Sequence 1), the sized character (Sequence 2) and the body animation (Sequence 3). A game developer has to put them together by hand, and nothing says where in the room the performer stands. This step makes one command produce one level that looks like the cover through the film camera.

## Goals

- One command: `.\scripts\run-scene.ps1 -Video clip.mp4 [-Height 1.80]`.
- One level `MAP_<clip>` with Sequence 1's blockout (untextured, named boxes, metres), the sized gray character from Sequence 2 standing in the room where the performer stands in the first analysed frame, facing the way they face, and `Film_Camera` moving like the film's camera.
- Playing `LS_<clip>` moves the character through the room like the film, with the camera cut on `Film_Camera`.
- A `cover.jpg` in the run's Saved folder: the film frame on the left, the Unreal view through `Film_Camera` at the same frame on the right.
- The existing three commands keep working unchanged.

## Non-goals (this step)

- Architectural detail (beams, columns, window grids, gallery). The blockout stays boxes; detail is a later step (user chose "(a) boxes are enough for now").
- Textures, likeness, several characters (the largest person is used, as in Sequence 2).
- Locking the character's root motion to the film frame by frame; only the start position and facing are placed.

## Anti-goals

- A level that looks right but has the character floating or sunk: the feet must be on the blockout floor.
- Silent misplacement: if the performer's position can't be found, say so.

## Approach (chosen)

Stage 1 runs once for both: the scene pipeline (Sequence 1) also finds the performer. In the frame where the reconstruction is aligned, it detects the largest person (`Segmenter.people` + `largest_person`), gets their keypoints (`PoseFinder`), lifts the ankles and hips to 3D with `character.lift` on that frame's point map, and maps them into the scene's world with the same alignment as the blockout. The ankle midpoint, dropped to the floor (z = 0), is the start position; the hip line's normal, flattened to the floor, is the facing. Both go into `scene.json` as a `performer` block (position in metres, yaw in degrees, the frame used, and why it is missing when it is). Sequence 2's measurement (`character.json`) runs as today.

Stage 2 reuses Sequence 2's character build (`CharacterBuild` with an `on_done` callback) and, instead of the character comparison level, builds Sequence 1's level and places the character actor at the performer position and yaw, then adds its animation track to the scene's level sequence. The cover image is taken in the editor by piloting `Film_Camera`, scrubbing the sequence to the frame and taking a screenshot, then composed with the film frame.

Fallback: no performer found → the character stands on the floor 3 m in front of the first camera, facing it, and the run warns "the performer's position was not found; the character is placed in front of the camera".

### Approaches considered

1. **One stage-1 pass that also locates the performer (chosen).** One reconstruction, so the character and the room share one world. Costs a pose pass on one frame (seconds).
2. Run Sequence 1 and 2 as they are and match their two reconstructions afterwards. Two reconstructions in two different alignments; matching them is fragile and doubles the GPU time.
3. Place the character by hand in the editor. No work for us, but it is exactly the manual step this is meant to remove.

## Constraints

- Same machine and models as today (6 GB GPU, MapAnything, Grounding DINO + SAM 2.1, ViTPose); no new model.
- `scene.json` keeps its version and adds the optional `performer` block, so older files still load.
- Repo language English; README.tr.md Turkish. Film frames stay out of the repo.

## Left to the builder

- Which analysed frame to use (first frame where the person and both ankles are found).
- How the root-motion origin of the body animation lines up with the placed actor (the actor transform is the animation's origin).
- Test layout, following the existing `scene/tests` and Unreal `tests` patterns.
