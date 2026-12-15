# UE 5.9 API notes (Sequence 3)

Read over MCP (`describe_toolsets`) from the running editor on December 14, 2026. UE 5.9.0, MetaHumanBodyTracker 1.0.0.

## Plugins (`.uplugin` names)

| What | Plugin name |
|---|---|
| MetaHuman Animator | `MetaHuman` |
| Markerless body tracking (Fab) | `MetaHumanBodyTracker`: experimental, `Engine/Plugins/Marketplace/MetaHumanBodyTracker_5.9` |
| Video ingest | `CaptureManagerEditor` |
| MCP server and tools | `ModelContextProtocol`, `AllToolsets`, `AllMetaHumanToolsets` |
| Video plane (comparison) | `MediaPlate` |

## Sequence 3 pipeline: three calls

The plan's "discover the Python names" step turned out unnecessary: Epic exposes the whole flow as tools. From Python the same functions are reached through `unreal.CaptureManagerIngestBlueprintLibrary` and `unreal.MetaHumanAnimatorScriptingSubsystem`.

1. **Ingest:** `CaptureManagerIngestBlueprintLibrary.StartMonoVideoIngest(videoFilePath, audioFilePath="", slate="", takeNumber=1, conversionParams)`
   - Long-running; returns a pending result that finally gives the path of the `FootageCaptureData` asset.
   - **Not safe to retry:** calling it twice with the same path creates two assets.
   - Errors start with an `[IngestFailed]` or `[Canceled]` tag.
2. **Generate the animation:** `MetaHumanAnimatorScriptingSubsystem.GenerateAnimationFromFootage(footage, params, outputLocation)`
   - Call `InspectFootageForPerformance(footage)` first. Its `Views[].Index` becomes `cameraIndex`, and `FrameRange` becomes `processingFrameRange`.
   - For a single camera: `inputType="MonoFootage"`, `enableOptions=["BodyTracking"]`, `disableOptions=["FaceTracking"]`. No Identity needed.
   - Then read `Value.AnimationDataStatus` and `Value.Diagnostics`. `PartiallyProduced` means a partial result; `NoValidAnimationData` is an error.
   - Don't rerun after success: reuse the Performance it created.
3. **Export:** `MetaHumanAnimatorScriptingSubsystem.ExportPerformanceAnimationSequence(performance, options)`
   - For the body: `bExportFace=false`, `bExportBody=true`.
   - With no target, the animation is bound to the **performer skeleton** and an `SK_` mesh is created beside it, so the first result can be seen without a MetaHuman.
   - To retarget, `targetSkeletonOrSkeletalMesh` must be a **Skeletal Mesh** (not a Skeleton). If `bodyRetargeter` is left empty, the standard MetaHuman retargeter is used.
   - If the asset already exists it fails with `AssetExists` and doesn't overwrite. That's why every run uses timestamped names (`naming.run_names`).

## Other useful tools

- `GetProcessingReadiness(performance)`: if processing can't run, names the first missing condition.
- `editor_toolset.toolsets.python_scripting.PythonScriptingTools.execute_python`: runs Python in the editor. Read its `read_me` before using it.
- For Sequencer: `LevelSequenceEditor.*`, `SequencerScripting.*`, `AnimationAssistantToolset.SequencerDirectorToolset`.

## First test: the Seraph scene (December 14, 2026)

A 6-second scene from The Matrix Reloaded: 1280×720, 23.976 fps, 144 frames. The camera slowly pushes in, and the legs leave the frame after ~2 seconds. The clip lives in `local/` and is not in the repo.

| Step | Time | Result |
|---|---|---|
| Ingest | 8 s | fps read correctly (24000/1001), no 0 fps problem |
| Body solve (RTX 3060 6 GB) | 348 s | body data in 143/144 frames, no memory error. Status `PartiallyProduced` |
| Export | a few s | `A_seraph_test`: 143 frames, 5.96 s, `SKEL_SMPLFN` skeleton, 64 bones |

The motion matches the scene: pelvis height goes from ~46 cm to ~90 cm (sitting → standing) and the pelvis moves ~1 m forward (walking toward the camera). Checked by eye in the editor.

**Retargeting to the standard skeleton.** Passing the plugin's `/MetaHumanBodyTracker/SKM_Body.SKM_Body` mesh as `targetSkeletonOrSkeletalMesh` (skeleton `metahuman_base_skel`, 342 bones, same bone names as Manny) makes the default retargeter move the animation onto the standard skeleton: `A_seraph_test_MH`, 143 frames. The forward walk moves to the `root` bone (root Y 2 → 103 cm, Z 0), so games can use it as root motion. The target must be a Skeletal Mesh, not a Skeleton.

**One-command pipeline.** `clappereal.pipeline` processed the same clip end to end in 5 min 35 s (ingest 7 s, body solve 328 s, export + scene a few s). Warning: 143/144 frames. From the command line (`scripts/run-sequence3.ps1`), including editor startup: 5 min 52 s, exit code 0.

Note: the performer skeleton is `/MetaHumanBodyTracker/SMPLFN/SKEL_SMPLFN`. The plugin uses an SMPL-based body model.

## Known quirks

- The MCP auto-start setting's section was renamed: use `[/Script/ModelContextProtocol.ModelContextProtocolSettings]` (`...ModelContextProtocolEngine...` is deprecated).
- On first launch the editor runs a long "slow task"; meanwhile tools are rejected with a "slow task" message.
- In UE 5.9 the `-ExecutePythonScript` command-line flag closes the editor as soon as the script returns (`Cmd: QUIT_EDITOR`). It can't be used for long, tick-driven work; instead `scripts/run-sequence3.ps1` leaves `Saved/ClappeReal/request.json` and opens the editor normally, and the project's `init_unreal.py` reads the request and starts the pipeline.
- If the editor is killed, the next launch shows a "Restore Packages" dialog and an unattended run waits there. `run-sequence3.ps1` deletes `Saved/Autosaves/PackageRestoreData.json` before launching.

## Default character: UE mannequin (2026-12-14)

- **The problem:** `SKM_Body` is a headless MetaHuman body with a female shape, so it looked wrong next to the source video.
- **The new default:** the pipeline now exports onto `/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body`.
  - It's a full-body UE mannequin with a head, 168 cm tall, on skeleton `SKEL_UEFN_Mannequin`, and it ships with the body tracker plugin.
  - The default retargeter handles it directly: 143/144 frames, same timing.
- **Using another character:** `--target` / `-Target` still picks any other Skeletal Mesh.
- **The solve is now saved:** the Capture Data and `PERF_` assets are saved, so a finished solve can be re-exported to another character later.
  - Before this they stayed in memory only and were lost when the editor closed. The exporter then failed with `INVALID_PERFORMANCE: Performance was null`.

**Limitation:** the solve only tracks what is in frame. In the Seraph clip the camera frames Seraph from the waist up after he stands (frame ~72 on). His three steps toward the camera come out as still legs (thigh angles barely change) plus about 30 cm of root slide. Filling in a walk for out-of-frame legs would be a separate feature.

## Sequence 1 models (2026-12-14)

All Apache 2.0, run from `scene/` (`clappereal_scene/models.py`):

- **MapAnything** (`facebook/map-anything-apache`, repo commit `b9e220c`): metric cameras and point maps from 12 frames in one pass; `memory_efficient_inference=True, minibatch_size=1` and fp16 fit 6 GB. Points come in the first camera's OpenCV frame (y down).
- **Grounding DINO** (`IDEA-Research/grounding-dino-base`) finds furniture, windows, doors and people by name; **SAM 2.1** (`facebook/sam2.1-hiera-large`) turns each box into a mask. People are cut out of every other mask and left out of the alignment score.
- transformers 5 loads SAM 2.1 from the video checkpoint with a warning about unused `sam2_video` weights; it is harmless.
- On a 6 GB GPU MapAnything must be deleted and the CUDA cache emptied before the segmenter is loaded; `reconstruct()` does this.
- Stage 1 never runs while the Unreal editor is open: the editor holds enough GPU memory to make MapAnything run out.

Unreal side (`clappereal/scene_import.py`): CineCamera focal length is set with `set_editor_property("current_focal_length", ...)`; camera rotations come from `MathLibrary.make_rot_from_xz(forward, up)` after swapping x and y; the sequence tick resolution equals the video frame rate so keys land on whole frames.


## Sequence 2 bone sizing (2026-12-15)

Checked in the running editor (UE 5.9.0) on `/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body`. That mesh has 88 bones on `SKEL_UEFN_Mannequin`, with twist bones (`thigh_twist_01_l`, `calf_twist_01/02_l`, `upperarm_twist_01/02_l`, `lowerarm_twist_01/02_l`).

- **`unreal.SkeletonModifier` changes the mesh's reference pose but not its skin.**
  - The calls are `set_skeletal_mesh(mesh)`, `get_bone_transform(name, global=False)`, `set_bone_transform(name, transform, move_children=True)` and `commit_skeleton_to_skeletal_mesh()`.
  - The mesh's `calf_l` went from 39.05 to 42.95 cm. The shared skeleton asset kept 39.05 cm, and the bone count stayed 88.
  - The vertices did not move: the bounding box was identical before and after.
- **The skin has to be moved first, with Geometry Script:**
  1. `GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh` gives a DynamicMesh with bone weights.
  2. `GeometryScript_BoneWeights.get_all_bones_info` gives the local and world transform per bone. `get_vertex_bone_weights(mesh, vid)` gives the weights per vertex.
  3. Move each vertex with linear blend skinning from the old to the new bone transforms, and write it back with `GeometryScript_MeshEdits.set_vertex_position`.
  4. `copy_mesh_to_skeletal_mesh` writes the mesh. Then apply `SkeletonModifier` for the reference pose.
  - 6009 vertices take under a second.
  - Python returns `(DynamicMesh, value)` tuples from these calls; take the non-mesh element. Read `GeometryScriptVectorList` with `convert_vector_list_to_array()`.
- **Rigid-segment mannequin.** Only moving children opens a gap at the joint, because the mannequin is made of rigid segments. The parent's vertices must stretch toward the scaled child instead:
  - In the parent's frame, the component along the child's direction is multiplied by the same factor.
  - Twist bones take their segment's factor, and their vertices stretch in the segment's parent frame.
  - With that, a 10% thigh and a 20% upper arm look seamless.
- **Retargeting.** The sized copy keeps `SKEL_UEFN_Mannequin`. `export_performance_animation_sequence` onto it gives 143/143 frames with the default retargeter.
- **The mannequin's own segment lengths** (metres, reference pose, used as `MANNEQUIN_M`):

  | thigh | shin | upper_arm | forearm | spine | neck_head | shoulder_width | hip_width |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 0.3905 | 0.4256 | 0.2665 | 0.2235 | 0.4408 | 0.1787 | 0.3556 | 0.1550 |

  - Bones: thigh = `calf_l` translation, shin = `foot_l`, upper_arm = `lowerarm_l`, forearm = `hand_l`.
  - Midpoints: spine is mid-`thigh` to mid-`upperarm`; neck_head is mid-`upperarm` to `head`.
  - Widths: shoulder_width is `upperarm_l`↔`upperarm_r`; hip_width is `thigh_l`↔`thigh_r`.
  - Heights in the reference pose: `head` at 1.520 m, `ball_l` at 0.031 m, `pelvis` at 0.931 m. The mesh is 1.676 m tall.

## Sequence 2 pose model (2026-12-15)

- **Model:** `usyd-community/vitpose-base-simple`. Its model card gives the license as `apache-2.0`. It is pinned to revision `a93ac0c67e0b7e2c55287d21d4c460c8f3c54d45`.
- **Loading:** `transformers.VitPoseForPoseEstimation` with `AutoProcessor`.
- **How it is called:** the model is top-down, so it needs the person's box. The processor takes boxes as COCO `[x, y, w, h]` per image.
- **Output:** `post_process_pose_estimation(outputs, boxes=...)[0][0]` gives `keypoints` (17×2 pixels, COCO order) and `scores`.
- **GPU memory:** on a 6 GB GPU, `character.run` frees Grounding DINO + SAM 2.1 before building it.
- **Speed:** on the Seraph clip, 12 frames take 1.8 s warm. The first run spends about 45 s downloading the weights.
