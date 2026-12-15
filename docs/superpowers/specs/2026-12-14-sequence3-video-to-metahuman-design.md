# Sequence 3 · Motion transfer from video to MetaHuman — short design

**Purpose**: ClappeReal is a product that will turn video into an editable Unreal scene for game developers, 3D animators and independent filmmakers. Sequence 3 only proves this: the body motion of one person in a 3–5 second video can be transferred to a ready-made MetaHuman without manual bone mapping, and played side by side with the source video.

**Goals**: everything from choosing the video to the MetaHuman playing should take one command. Direction, order, timing and foot contact must pass the check table in the [first prototype](../../first-prototype.md) document.

**Out of scope**: face and expressions, character likeness, clothing, environment, camera and lighting matching (Sequence 2–Sequence 1), a web platform, and more than one person.

**Counts as failure**: if the animation is only usable after manual cleanup, or if the pipeline works on just one special clip.

**Constraints**: Windows, RTX 3060 Laptop (6 GB VRAM), Unreal Engine 5.9.0, Epic's free MetaHuman Animator Markerless Motion Capture plugin.

## Approaches considered

| Approach | Pros | Cons |
| --- | --- | --- |
| **A · Everything inside Unreal 5.9 (chosen)** | No model training or bone mapping. Can be automated with Python. Can later become an Unreal plugin directly. | Depends on Epic's plugin. Unknown whether 6 GB VRAM is enough. |
| B · Our own pipeline outside Unreal (FBX from a model such as GVHMR) | Independent of Unreal; could run on a web server later. | Heavy setup, retargeting is on us, quality likely lower. |
| C · Cloud service (DeepMotion, Rokoko, etc.) | Fastest path. | Costs money and adds an external dependency; doesn't differentiate the product. |

We chose A. B will be revisited if running Unreal on a server proves hard at the web-platform stage.

## Design

1. **Unreal project**: an empty 5.9 project in `unreal/ClappeRealV1`. The Markerless Motion Capture and Python Editor Script plugins are enabled, and a ready-made MetaHuman is added to the project.
2. **One-command Python script** (`unreal/ClappeRealV1/Content/Python/clappereal_sequence3.py`) does, in order:
   1. Ingests the video into MetaHuman Animator.
   2. Runs markerless processing.
   3. Applies the resulting body animation to the MetaHuman.
   4. Creates a Level Sequence: the source video plays on a plane next to the MetaHuman, on the same timeline.
3. **Test clip**: the person stands still briefly, then raises their right arm, steps to the side and lowers the arm. The clip lives under `/local/` and stays out of git.

## Research notes (December 14, 2026)

Sources: Epic's MetaHuman documentation (mono video, Python scripts, hardware and capture guidelines) and the MetaHuman 5.9 announcement.

- **Required plugins:** MetaHuman Animator, MetaHuman Animator Markerless Motion Capture (Fab), Capture Manager and Live Link Hub. The markerless plugin is experimental and Windows-only.
- **Editor workflow:**
  1. In Live Link Hub's Capture Manager, *Mono Video Ingest* brings the video in; the result is a Capture Data asset (`/Game/CaptureManager/Imports`).
  2. Create a *MetaHuman Performance* asset. Settings: Body Tracking on, Facial Tracking off, Head Movement Mode: Disable. Then run **Process**.
  3. **Export Animation** → choose *Existing Skeleton* and point it at the MetaHuman. The result is an Animation Sequence that fits the MetaHuman skeleton directly; no separate retarget needed.
  4. In a Level Sequence, add this animation to the MetaHuman's Body track and delete the ControlRig track.
- **Python:** Epic says every step can be run from Python in 5.9. But the docs give no script or class names for body processing. Samples shipped with the plugin: `process_performance.py`, `export_performance.py`, `process_audio_performance.py`. Invocation: `UnrealEditor.exe Project.uproject -ExecutePythonScript="script.py --capture-data-package-path /Game/..."`. The real API names will be found after install by inspecting the plugin folder and the `unreal` module.
- **Hardware risk:** Epic recommends at least an RTX 3070 / 8 GB VRAM with 16 cores / 32 GB RAM. This machine has an RTX 3060 Laptop / 6 GB VRAM, i7-12700H (14 cores) and 16 GB RAM. Short clips lower the memory need, but this must be confirmed in the first test. If it isn't enough, approach B is reconsidered.
- **Capture guidelines:**
  - **Image:** HD or 4K, 60 fps, H.264 (CRF 18 or better, about 25 Mbps for HD).
  - **Framing:** the person is visible head to toe with margin at the edges; the camera is level and at mid height.
  - **Camera:** static (tripod).
  - **Lighting:** even and soft; no hard shadows or backlight.
  - **Clothing:** close-fitting or plain clothes, not the same color as the background.
  - **People:** one person, nothing blocking them.
  - A community note: if the Capture Data fps shows as 0, fix it by hand.

## To settle during implementation

- Exact names of the Python API calls: settled, see the [API notes](../../api-notes.md).
- In what form the animation is saved (Animation Sequence or a Sequencer recording).
- If 6 GB VRAM isn't enough: split the processing or lower the resolution.
