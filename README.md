# ClappeReal

*motioned to unreal*

**Turn any video into an Unreal Engine scene.**

English · [Türkçe](README.tr.md)

![ClappeReal concept: a film frame on the left, the same scene as a gray 3D model on the right.](assets/ClappeReal-cover.png)

ClappeReal aims to carry the performance in a short video into an editable Unreal Engine scene. The first step transfers the body motion of the person in the video onto a ready-made character automatically.

**Status · V1 works.** One command turns a 3–5 second clip into a body animation on the standard UE mannequin skeleton, plus a scene that plays it next to the source video. The cover above is a concept image of the target transformation.

## First prototype

1. The user provides a 3–5 second video.
2. ClappeReal extracts the body motion of the person in it.
3. The motion is transferred automatically onto a character in Unreal Engine.
4. The user plays the animation in Unreal Engine and compares it with the source video.

For example, if the person in the video takes two steps and looks back, the character should take the steps and turn in the same order and with the same timing.

[Prototype scope, first test and open technical decisions](docs/first-prototype.md)

## How to run

You need: Windows, Unreal Engine 5.9 with the **MetaHuman Body Tracker** plugin from Fab (installed to the engine), and a GPU with 6 GB+ of memory.

With Unreal Editor closed, in PowerShell:

```powershell
.\scripts\run-v1.ps1 -Video C:\clips\scene.mp4
```

The editor opens, processes the video (about 6 minutes for a 6-second clip on a 6 GB laptop GPU; see [performance](docs/performance.md)) and closes. Then open the `unreal/ClappeRealV1/ClappeRealV1.uproject` project, open the `MAP_<clip>` level in `Content/ClappeReal/<clip>_<date>/` and play the `LS_<clip>` sequence. The character is a plain UE mannequin (`SKM_UEFN_Body`). The animation (`A_<clip>`) is on its standard skeleton, so you can retarget it to your own character. To export onto another Skeletal Mesh, pass `-Target`, e.g. `-Target /MetaHumanBodyTracker/SKM_Body` for the MetaHuman body skeleton (headless body).

If the editor is already open, type this in the Python line of the Output Log:

```
py clappereal_v1.py --video "C:/clips/scene.mp4"
```

**Best input:** the whole body in frame. Body parts that leave the frame aren't tracked: if the legs are cut off while the person walks, the character's legs stay still and it only slides forward.

Tests (no Unreal needed): `python -m unittest discover -s unreal/ClappeRealV1/Content/Python/tests`

## Long-term goal

We want to rebuild the look, motion and surroundings of the person in the video in a single 3D scene. Keeping the recorded performance, the user should be able to swap the character, move the camera to another angle and adjust the lighting.

## Images

- [ClappeReal logo](assets/ClappeReal-logo.png) · Circular clapperboard icon and wordmark
- [Current cover](assets/ClappeReal-cover.png) · From film frame to 3D scene, 780 × 438 pixels
