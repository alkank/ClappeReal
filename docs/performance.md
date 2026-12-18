# Performance

How long ClappeReal takes and what it produces, per machine. Add a row whenever you run on new hardware or change the pipeline.

## How it's measured

Every run writes its step times and the machine it ran on to `Saved/ClappeReal/last_run.json` and appends the same record to `Saved/ClappeReal/runs.jsonl` (`clappereal/stats.py`). Print table rows from the history with:

```powershell
cd unreal/ClappeReal/Plugins/ClappeReal/Content/Python && python clappereal/stats.py ../../../../Saved/ClappeReal/runs.jsonl
```

Steps:

- **Ingest**: copies the video into a Capture Data asset.
- **Body solve**: MetaHuman body tracking, on the GPU.
- **Export + scene**: retargets onto the character, then builds the comparison level and sequence.

The total is from the start of ingest to the saved scene. It doesn't include opening the editor; `scripts/run-sequence3.ps1` adds about 1 minute of editor start and shutdown.

## Sequence 1: video → scene blockout

Test clip: `seraph_test.mp4`, 6.0 s, 144 frames at 23.976 fps, 1280×720; the longest shot (frames 3–143) is used, 12 frames from it. Output: `scene.json` with floor, back wall, 1 window, 2 benches and 1 table, and the Unreal level and sequence. Times are from `runs.jsonl` (`"kind": "scene"`); stage 1 includes loading the models from the local cache, not the first download, and none of it counts editor start and shutdown (about 1 minute more with `run-sequence1.ps1`).

| Run | Read video | Cameras + points (MapAnything) | Align + walls | Objects (DINO + SAM 2) | Build in Unreal | Total | Machine |
|---|---|---|---|---|---|---|---|
| seraph_test_20261214_201211_scene | 0:06 | 1:21 | 0:01 | 0:17 | 0:01 | 1:46 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |

Takeaways:

- Reconstruction is about 80% of the time. Earlier runs of the same clip took 93–106 s for it, depending on what else used the GPU.
- Alignment checks on this run: floor 0.018 m and window 0.74 IoU pass; benches 0.69 and 0.54 IoU pass; the table (0.38 IoU, its box is too deep) and the back wall (0.068 m: the reconstructed wall is about 14 cm thick from view to view) are flagged.
- After the table fix (stage 1 alone, 100.4 s): table 0.73 IoU with a 0.60 m deep box (was 1.03 m), benches 0.70 and 0.76, window 0.74, floor 0.018 m. Only the back wall is flagged. Object scores now compare the box with the filled outline of the object's mask, because a table's mask has gaps between its legs.


## The whole scene: video → room + character

`run-scene.ps1`: stage 1 runs Sequence 1's scene and Sequence 2's measurements on one reconstruction and places the performer; stage 2 is Sequence 2's sizing, solves and exports, then Sequence 1's level with the character in it and the cover (a scene capture through `Film_Camera`). Times are from `runs.jsonl` (`"kind": "combined"`); editor start and shutdown are not counted.

| Run | Clip | Stage 1 (scene + measure) | Ingest | Body solve | Exports | Face solve | Level | Cover | Total | Machine |
|---|---|---|---|---|---|---|---|---|---|---|
| seraph_test_20261216_093329_combined | 6.0 s, 144 frames | 2:38 | 0:08 | 5:42 | 0:04 | 0:04 | 0:03 | 0:02 | 8:44 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |

Takeaways:

- Reading the clip once for both the room and the performer costs about as much as Sequence 2's measuring alone; the body solve is still most of the time.
- `seraph_test`: the ankles are never in frame, so the character was placed under the hips (frame 3); facing from the shoulders, since the hips' depth was about 40 cm off in that frame.

## Stage 1 with the editor open

The plugin can run stage 1 while the editor stays open, if the GPU has room. Measured with the whole-scene stage 1 on `seraph_test.mp4`, sampling `nvidia-smi` every second:

| When | Editor | GPU used before → peak | Free while idle | Result | Machine |
|------|--------|------------------------|-----------------|--------|---------|
| 2026-12-17 | closed | 1203 → 5903 MiB | 4792 MiB | finished in 2:33 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |
| 2026-12-17 | open, idle | 2173 MiB before | 3822 MiB | 2 of 3 runs crashed while loading the MapAnything weights (access violation); 1 finished in 3:05 | same |

Stage 1 needs about 4.7 GB of GPU memory, so on a 6 GB card it doesn't fit beside the editor: the plugin's Auto mode restarts the editor there. Keep editor open is meant for cards with 8 GB or more.

The crashes are not GPU memory: loading MapAnything's 4.6 GB weights also needs that much RAM plus paging file, and beside the editor Windows reported "the paging file is too small" (os error 1455). With 16 GB of RAM, stage 1 crashed once with the editor closed too, while a browser and other apps held memory; it finished on the next try. Close memory-hungry apps before a run, or give Windows a larger paging file.

## Sequence 2: video → sized character

Stage 1 measures the performer (MapAnything for scale, Grounding DINO + SAM 2 for the person, ViTPose for the joints, 12 frames); stage 2 is Sequence 3's ingest and body solve, plus sizing the mannequin, a second export onto the plain mannequin, a face-only solve and the level. Times are from `runs.jsonl` (`"kind": "character"`); stage 1 loads its models from the local cache, and editor start and shutdown (about 1 minute with `run-sequence2.ps1`) are not counted.

| Run | Clip | Measure (stage 1) | Size | Ingest | Body solve | Exports | Face solve | Checks + level | Total | Machine |
|---|---|---|---|---|---|---|---|---|---|---|
| seraph_test_20261215_191859_character | 6.0 s, 144 frames | 3:11 | 0:00 | 0:09 | 5:53 | 0:06 | 0:04 | 0:03 | 9:27 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |
| seraph_fullbody_20261215_193716_character | 2.3 s, 54 frames | 3:08 | 0:00 | 0:07 | 4:01 | 0:05 | 0:03 | 0:04 | 7:29 | same |

Takeaways:

- The body solve is still most of the time; the measuring stage adds about 3 minutes whatever the clip length (reconstruction is about 100 s of it).
- `seraph_test` (medium shot, legs out of frame): upper arm 35 cm and spine 51 cm trusted; legs, forearm, neck, shoulders and hips kept the mannequin's lengths, so sizing was not applied. Face on 124 of 144 frames, foot contact unchanged.
- `seraph_fullbody` (Seraph's Test, 25.4–27.7 s; wide shot, two fighters overlapping, backs to camera; given height 1.80 m): the first run measured the two people as one figure (1.60 m). After the fix each person gets their own mask: the largest (Neo, in profile) was measured, thigh 34 cm and shin 41 cm trusted, the rest unseen, so sizing was not applied (run `seraph_fullbody_20261215_195128_character`, 6:28 in total, stage 1 2:22). The face was never seen, so the head was left still. A single, front-facing, full-body clip is still needed to check sizing against a known height. Sizing itself was checked with set lengths: a 43 cm thigh comes out at 43.0 cm and the feet stay on the floor.

## Sequence 3: video → body animation

Test clip: `seraph_test.mp4`, 6.0 s, 144 frames at 23.976 fps, 1280×720. Output: one animation (143 frames with body data), a comparison level and a level sequence.

| Run | Character | Clip | Body frames | Ingest | Body solve | Export + scene | Total | Machine |
|---|---|---|---|---|---|---|---|---|
| seraph_test_20261214_182425 | SKM_UEFN_Body | 6.0 s | 143/144 | 0:08 | 5:27 | 0:02 | 5:37 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |

Earlier runs on the same machine, from before step times were recorded (totals only):

| When | How | Character | Total |
|---|---|---|---|
| 2026-12-14 09:55 | in the editor | SKM_Body | 5:35 |
| 2026-12-14 13:21 | `run-sequence3.ps1`, including editor start/stop | SKM_Body | 5:52 |
| 2026-12-14 17:44 | `run-sequence3.ps1`, including editor start/stop | SKM_Body | 6:54 |

Takeaways:

- The body solve is about 97% of the time: roughly **55 s of processing per second of video** on an RTX 3060 Laptop GPU with 6 GB.
- Ingest, export and scene building together take about 10 s.

**Machine:** Intel Core i7-12700H (14 cores, 20 threads), 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB (driver 621.47), SK hynix NVMe SSD, Windows 11 Pro, Unreal Engine 5.9.0.

## Body motion (SAM 3D Body)

The Unity path gets the performer's motion from [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) instead of Unreal. Measured on 2026-12-17 on `seraph_test` (shot 3–143, 141 frames, 1280×720), one person box per frame from Grounding DINO, the film camera's focal length from `scene.json`, body decoder only:

| Backbone | Precision | Person boxes | Model load | Pose, per frame | Pose, all frames | GPU peak (PyTorch) | GPU peak (whole card) |
|---|---|---|---|---|---|---|---|
| ViT-H (`facebook/sam-3d-body-vith`) | fp32 | 67 s | 10 s | 0.29 s | 43 s | 3.0 GB | 5.6 GB |
| ViT-H | fp16 | — | — | fails: the MHR body model's sparse matrix product has no half-precision CUDA kernel | | | |

Takeaways:

- ViT-H in fp32 fits on the 6 GB card and does every frame: about **2 minutes for a 6-second clip**, well inside the 10-minute budget, so no frames are skipped.
- Finding the person box is the slow part (Grounding DINO, about 0.5 s per frame); the pose itself is under 0.3 s.
- The whole-card peak includes about 2.3 GB that Windows and open apps hold on this machine.
- The DINOv3 backbone was not tried: it is a third larger than ViT-H and the card has no room left for it.
- SAM 3D Body runs the MHR body model from the `mhr_model.pt` in the checkpoint (`MOMENTUM_ENABLED` set), so neither the `mhr` package nor PyMomentum is installed.

In the pipeline (`combined --motion`, seraph_test, 141 frames): person boxes 62 s, poses 52 s, about **2 minutes** for the motion step on top of stage 1's 2.5 minutes. The model's joints land on ViTPose's keypoints within 0.10 of the box height on all 141 frames (median 0.012).

## Unity: whole scene from video

Tools ▸ ClappeReal ▸ *Whole scene from video...* (stage 1 with `--motion` beside the editor, then the scene, the cover and the summary), measured on 2026-12-18 on the same machine (6 GB GPU, 16 GB RAM), Unity 6000.7 in batch mode with graphics:

| Clip | Stage 1 total | Motion step (boxes + poses) | Frames in the motion | Missing frames | Joints within 0.10 of the box height | By eye |
|---|---|---|---|---|---|---|
| seraph_test (path `My Clips\take[1] ç.mp4`) | 322 s | 64 s + 61 s | 141 | 0 | 141 / 141 | sits on the table, stands and walks like Seraph; at the end of the shot about a chin height low |
| parasite | 241 s | 38 s + 39 s | 84 | 0 | 84 / 84 | the foreground man, seen from behind, in his place |
| bane | 290 s | 57 s + 53 s | 121 | 0 | 68 / 103 | follows the largest person: the blurred man filling the left of the frame |
| dune | 232 s | 33 s + 16 s | 78 | 29 | 1 / 6 | a crowd with no clear performer: the mannequin does not line up with anyone |

Takeaways:

- A run takes 4–5.5 minutes; the motion step adds about 1–2 minutes to stage 1.
- The performer is the largest person in the first frame of the shot. In crowds and over-the-shoulder shots that is often not the person you mean; there is no way to pick another one yet.
- The joint check only counts frames where ViTPose found at least five sure keypoints, so a low count (dune: 6) means the person was mostly unseen, not only that the pose was wrong.

## Blender: whole scene from video

File ▸ ClappeReal ▸ *Whole scene from video...* (the same stage 1 run, then the new scene, the Workbench cover and the summary), measured on 2026-12-18 on the same machine, Blender 5.3.1 in background mode:

| Clip | Total | Motion step (boxes + poses) | Frames in the motion | Missing frames | Joints within 0.10 of the box height | Cover against Unity's |
|---|---|---|---|---|---|---|
| seraph_test (path `seraph [take 1] ğ.mp4`) | 234 s | 59 s + 50 s | 141 | 0 | 141 / 141 | same pose, framing and room |
| parasite | 200 s | 36 s + 35 s | 84 | 0 | 84 / 84 | same |
| bane | 235 s | 53 s + 44 s | 121 | 0 | 68 / 103 | same |
| dune | 168 s | 33 s + 14 s | 78 | 29 | 1 / 6 | same |

The only difference in the covers: Blender's background is black where Unity draws its sky. Building the scene and the cover takes about 2 s; the rest is stage 1. These runs are about a minute faster than the Unity ones, which had the editor's graphics on the same 6 GB card.

## Fab build: whole scene in a fresh project

The Fab package (`scripts\build-fab-plugin.ps1`, RunUAT BuildPlugin, 0 warnings) installed into an empty UE 5.9 project outside the repo, stage 1 set up from the plugin's own kit in `%LOCALAPPDATA%\ClappeReal\stage1-1.0.0`, RTX 6 GB:

| Clip | Total | Stage 1 | Body solve | Body frames |
|---|---|---|---|---|
| seraph | 559 s | 190 s | 345 s | 143/144 |

The cover matches the repo project's run of the same clip.
