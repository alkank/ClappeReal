# UE 5.9 API notes (V1)

Read over MCP (`describe_toolsets`) from the running editor on December 14, 2026. UE 5.9.0, MetaHumanBodyTracker 1.0.0.

## Plugins (`.uplugin` names)

| What | Plugin name |
|---|---|
| MetaHuman Animator | `MetaHuman` |
| Markerless body tracking (Fab) | `MetaHumanBodyTracker`: experimental, `Engine/Plugins/Marketplace/MetaHumanBodyTracker_5.9` |
| Video ingest | `CaptureManagerEditor` |
| MCP server and tools | `ModelContextProtocol`, `AllToolsets`, `AllMetaHumanToolsets` |
| Video plane (comparison) | `MediaPlate` |

## V1 pipeline: three calls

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

**One-command pipeline.** `clappereal.pipeline` processed the same clip end to end in 5 min 35 s (ingest 7 s, body solve 328 s, export + scene a few s). Warning: 143/144 frames. From the command line (`scripts/run-v1.ps1`), including editor startup: 5 min 52 s, exit code 0.

Note: the performer skeleton is `/MetaHumanBodyTracker/SMPLFN/SKEL_SMPLFN`. The plugin uses an SMPL-based body model.

## Known quirks

- The MCP auto-start setting's section was renamed: use `[/Script/ModelContextProtocol.ModelContextProtocolSettings]` (`...ModelContextProtocolEngine...` is deprecated).
- On first launch the editor runs a long "slow task"; meanwhile tools are rejected with a "slow task" message.
- In UE 5.9 the `-ExecutePythonScript` command-line flag closes the editor as soon as the script returns (`Cmd: QUIT_EDITOR`). It can't be used for long, tick-driven work; instead `scripts/run-v1.ps1` leaves `Saved/ClappeReal/request.json` and opens the editor normally, and the project's `init_unreal.py` reads the request and starts the pipeline.
- If the editor is killed, the next launch shows a "Restore Packages" dialog and an unattended run waits there. `run-v1.ps1` deletes `Saved/Autosaves/PackageRestoreData.json` before launching.

## Default character: UE mannequin (2026-12-14)

- **The problem:** `SKM_Body` is a headless MetaHuman body with a female shape, so it looked wrong next to the source video.
- **The new default:** the pipeline now exports onto `/MetaHumanBodyTracker/SMPLFN/SKM_UEFN_Body`.
  - It's a full-body UE mannequin with a head, 168 cm tall, on skeleton `SKEL_UEFN_Mannequin`, and it ships with the body tracker plugin.
  - The default retargeter handles it directly: 143/144 frames, same timing.
- **Using another character:** `--target` / `-Target` still picks any other Skeletal Mesh.
- **The solve is now saved:** the Capture Data and `PERF_` assets are saved, so a finished solve can be re-exported to another character later.
  - Before this they stayed in memory only and were lost when the editor closed. The exporter then failed with `INVALID_PERFORMANCE: Performance was null`.

**Limitation:** the solve only tracks what is in frame. In the Seraph clip the camera frames Seraph from the waist up after he stands (frame ~72 on). His three steps toward the camera come out as still legs (thigh angles barely change) plus about 30 cm of root slide. Filling in a walk for out-of-frame legs would be a separate feature.

## V3 models (2026-12-14)

All Apache 2.0, run from `scene/` (`clappereal_scene/models.py`):

- **MapAnything** (`facebook/map-anything-apache`, repo commit `b9e220c`): metric cameras and point maps from 12 frames in one pass; `memory_efficient_inference=True, minibatch_size=1` and fp16 fit 6 GB. Points come in the first camera's OpenCV frame (y down).
- **Grounding DINO** (`IDEA-Research/grounding-dino-base`) finds furniture, windows, doors and people by name; **SAM 2.1** (`facebook/sam2.1-hiera-large`) turns each box into a mask. People are cut out of every other mask and left out of the alignment score.
- transformers 5 loads SAM 2.1 from the video checkpoint with a warning about unused `sam2_video` weights; it is harmless.
- On a 6 GB GPU MapAnything must be deleted and the CUDA cache emptied before the segmenter is loaded; `reconstruct()` does this.
- Stage 1 never runs while the Unreal editor is open: the editor holds enough GPU memory to make MapAnything run out.

Unreal side (`clappereal/scene_import.py`): CineCamera focal length is set with `set_editor_property("current_focal_length", ...)`; camera rotations come from `MathLibrary.make_rot_from_xz(forward, up)` after swapping x and y; the sequence tick resolution equals the video frame rate so keys land on whole frames.

