# ClappeReal

*motioned to unreal*

**Turn any video into an Unreal Engine scene.**

English · [Türkçe](README.tr.md)


![ClappeReal concept: a film frame on the left, the same scene as a gray 3D model on the right.](assets/ClappeReal-cover.png)

![Unreal Engine](https://img.shields.io/badge/unrealengine-%23313131.svg?style=for-the-badge&logo=unrealengine&logoColor=white)
**![Unity](https://img.shields.io/badge/unity-%23000000.svg?style=for-the-badge&logo=unity&logoColor=white)**
![Blender](https://img.shields.io/badge/blender-%23F5792A.svg?style=for-the-badge&logo=blender&logoColor=white)
![Python](https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Security Rating](https://sonarcloud.io/api/project_badges/measure?project=alkank_ClappeReal&metric=security_rating)](https://sonarcloud.io/summary/new_code?id=alkank_ClappeReal)

<a href="https://www.producthunt.com/products/attach?utm_source=badge-follow&utm_medium=badge&utm_source=badge-attach" target="_blank"><img src="https://api.producthunt.com/widgets/embed-image/v1/follow.svg?product_id=110350&theme=dark" alt="Attach - Identify&#0032;your&#0032;most&#0032;engaged&#0032;leads&#0044;&#0032;close&#0032;more&#0032;leads&#0046; | Product Hunt" style="width: 250px; height: 54px;" width="250" height="54" /></a><a href="https://www.nxgntools.com/tools/clappereal?utm_source=clappereal" target="_blank" rel="noopener" style="display: inline-block; width: auto;">
    <img src="https://www.nxgntools.com/api/embed/clappereal?type=LAUNCHING_SOON_ON" alt="Launching soon on NxGn Tools" style="height: 48px; width: auto;" />
</a>

ClappeReal aims to carry the performance in a short video into an editable Unreal Engine scene. The first step transfers the body motion of the person in the video onto a ready-made character automatically.

**Status.** Three commands, one per sequence. **Sequence 1, first version:** an interior clip becomes an editable blockout of the room (floor, walls, windows, furniture) with the film camera's move; on the test clip the benches, the table and the window line up with the film, and the back wall is flagged because the reconstructed wall is noisy, so check the warnings. **Sequence 2, first version:** the gray mannequin is sized to the performer and gets their face animation on a gray head; on the test clip only the arms and spine could be measured, so the mannequin keeps its own proportions there, and sizing from real footage still needs a clean full-body clip. **Sequence 3 works:** a 3–5 second clip becomes a body animation on the standard UE mannequin skeleton, plus a scene that plays it next to the source video. All three also ran on three film clips they weren't tuned on; see [film tests](docs/film-tests.md). The cover above is a concept image of the target transformation.

## First prototype

1. The user provides a 3–5 second video.
2. ClappeReal extracts the body motion of the person in it.
3. The motion is transferred automatically onto a character in Unreal Engine.
4. The user plays the animation in Unreal Engine and compares it with the source video.

For example, if the person in the video takes two steps and looks back, the character should take the steps and turn in the same order and with the same timing.

[Prototype scope, first test and open technical decisions](docs/first-prototype.md)

## Install with an AI agent

Paste this into a coding agent (Claude Code, Codex, Cursor...) on your Windows PC. It checks which of Unreal Engine, Unity and Blender you have and installs ClappeReal into each one.

```text
Install ClappeReal (https://github.com/alkank/ClappeReal) on this Windows PC. Ask me before installing any program.

1. Check: Windows 64-bit, an NVIDIA GPU with 6 GB or more (nvidia-smi), git and uv (https://docs.astral.sh/uv/).
   Offer to install git or uv with winget if missing. If there is no NVIDIA GPU, stop and tell me why.
2. Clone the repo to a folder I choose (default %USERPROFILE%\ClappeReal), then set up stage 1 once in it:
   cd <clone>\scene
   uv sync --locked
   git clone https://github.com/facebookresearch/sam-3d-body vendor\sam-3d-body
   git -C vendor\sam-3d-body checkout -q b5c765a0d89d789985e186d396315e7590887b94
3. Find which engines are installed and tell me:
   - Unreal Engine 5.9: Engine\Binaries\Win64\UnrealEditor.exe under %USERPROFILE%\Epic Games\UE_5.9 or
     C:\Program Files\Epic Games\UE_5.9 (if not found, ask me where it is)
   - Unity 6: C:\Program Files\Unity\Hub\Editor\6000.*
   - Blender 5: C:\Program Files\Blender Foundation\Blender 5.*\blender.exe
   For a missing engine, ask me. Blender can be installed with "winget install BlenderFoundation.Blender" if I agree.
   Unreal (Epic Games Launcher) and Unity (Unity Hub) need my own account: tell me how to install them and skip them.
4. Install ClappeReal into every engine that is installed:
   - Unreal: ask which project. Download the latest release's ClappeReal-*-UE5.9-Win64.zip
     (gh release download -R alkank/ClappeReal -p "*UE5.9-Win64.zip", or the Releases page) and unzip it so that
     <project>\Plugins\ClappeReal\ClappeReal.uplugin exists. Add {"Name": "ClappeReal", "Enabled": true} to the
     .uproject "Plugins" list. Write <project>\Saved\Config\ClappeReal.json as {"folder": "<clone>", "mode": "auto"}.
     I install MetaHuman Body Tracker from Fab myself.
   - Unity: ask which Unity 6 project. Add
     "com.clappereal.unity": "https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity"
     to "dependencies" in Packages\manifest.json, and write ProjectSettings\ClappeReal.json as {"folder": "<clone>"}
     with forward slashes.
   - Blender: create <clone>\blender\dist, then run
     blender --command extension build --source-dir <clone>\blender\clappereal --output-dir <clone>\blender\dist
     blender --command extension install-file -r user_default -e <clone>\blender\dist\clappereal-<version>.zip
     blender --background --python-expr "import bpy; p = bpy.context.preferences.addons['bl_ext.user_default.clappereal'].preferences; p.folder = r'<clone>'; bpy.ops.wm.save_userpref()"
5. Unity and Blender use SAM 3D Body, whose checkpoint is gated. Tell me to request access at
   https://huggingface.co/facebook/sam-3d-body-vith and then run <clone>\scene\.venv\Scripts\hf.exe auth login myself.
   Never ask for or handle my Hugging Face token.
6. Finish with a summary: what you installed and where, what I still have to do, and how to start
   (Unreal and Unity: Tools > ClappeReal > Whole scene from video...; Blender: File > ClappeReal > Whole scene from video...).
```

## Install as a plugin

ClappeReal is an editor plugin, so you can run it from your own Unreal 5.9 project.

**Download** (no clone, no compiler): get `ClappeReal-1.1.1-UE5.9-Win64.zip` from the [latest release](https://github.com/alkank/ClappeReal/releases/latest) and unzip it into your project's `Plugins/` folder. Enable **ClappeReal** in Edit ▸ Plugins, then run Tools ▸ ClappeReal ▸ *Set up stage 1...* once (needs [uv](https://docs.astral.sh/uv/) and git). It copies stage 1 to `%LOCALAPPDATA%\ClappeReal\stage1-<version>` and installs its Python environment there. **MetaHuman Body Tracker** must be installed to the engine from Fab. The package is built with `scripts\build-fab-plugin.ps1`.

**From a clone** (Python only, no compiler needed):

1. Clone this repo. Stage 1 (the GPU models that read the video) runs from the clone's `scene/` folder.
2. Copy `unreal/ClappeReal/Plugins/ClappeReal` into your project's `Plugins/` folder and enable **ClappeReal** in Edit ▸ Plugins. It turns on the engine plugins it needs; **MetaHuman Body Tracker** must be installed to the engine from Fab.
3. If your project isn't the sample one in this repo, set the ClappeReal folder once: Tools ▸ ClappeReal ▸ *Settings...* opens `Saved/Config/ClappeReal.json`; put your clone's path in `folder`.
4. Run Tools ▸ ClappeReal ▸ *Set up stage 1...* once (needs [uv](https://docs.astral.sh/uv/)). The models (about 6 GB) download on the first run.

Then pick *Whole scene from video...*, *Room from video...*, *Character from video...* or *Animation from video...* and choose a clip. The level opens when it is built, with a summary of what was measured and any warnings.

Stage 1 needs about 4.7 GB of GPU memory. The `mode` setting decides where it runs:

- **auto** (default): beside the open editor if the GPU has room, otherwise the editor asks you to save, closes, runs stage 1 and opens again with the finished level. On a 6 GB card it restarts.
- **keep_open**: always beside the editor, behind a progress window with Cancel. Meant for cards with 8 GB or more.
- **restart**: always close the editor for stage 1.

Loading stage 1's models also needs about 5 GB of free RAM (plus paging file). With 16 GB, close memory-hungry apps first ([performance](docs/performance.md)).

The scripts below still work for unattended runs.

## Unity

The same whole scene, built in Unity 6 without Unreal: the room's gray boxes, `Film_Camera` with the film camera's move, and a gray mannequin sized to the performer that moves like them. The motion comes from [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) and is saved as a Humanoid animation clip, so any humanoid character can play it.

1. Clone this repo. Stage 1 runs from the clone's `scene/` folder.
2. In your Unity 6 project: Window ▸ Package Manager ▸ + ▸ *Install package from git URL...* and enter `https://github.com/alkank/ClappeReal.git?path=unity/com.clappereal.unity`.
3. Tools ▸ ClappeReal ▸ *Settings...*: choose your clone. It is saved in `ProjectSettings/ClappeReal.json`.
4. Tools ▸ ClappeReal ▸ *Set up stage 1...* once (needs [uv](https://docs.astral.sh/uv/) and git). It installs stage 1 and SAM 3D Body's code in a command window.
5. SAM 3D Body's checkpoint is gated on Hugging Face: request access at [facebook/sam-3d-body-vith](https://huggingface.co/facebook/sam-3d-body-vith), and once it is granted run `scene\.venv\Scripts\hf.exe auth login` from your clone.

Then pick Tools ▸ ClappeReal ▸ *Whole scene from video...* and choose a clip. Stage 1 runs beside the editor behind a progress bar with Cancel (about 5 minutes for a 6-second clip on a 6 GB card), then the scene opens in `Assets/ClappeReal/<clip>_<date>/` with a summary and `cover.jpg` (the film frame next to the same frame through `Film_Camera`). Press Play: the mannequin and the camera follow the clip.

You get plain gray materials in the Built-in render pipeline and URP. HDRP is not supported yet: the scene is built, but materials may look wrong and there is no cover.

What to expect: the motion covers the clip's longest shot. Where the performer is hidden, the mannequin holds its last pose. Where the floor is out of view, the scene camera's height can drift; the camera is then lowered so the feet stay on the floor, and the room's horizontal edges can sit a little off the film.

Tests: open `unity/ClappeRealSample` (Unity 6000.7) and run the EditMode tests in Window ▸ General ▸ Test Runner.

## Blender

The same whole scene in Blender 5: the room's gray boxes in a `Room` collection, `Film_Camera` (the active camera) with the film camera's move, and a gray mannequin armature sized to the performer and keyed with the motion from [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body).

1. Clone this repo. Stage 1 runs from the clone's `scene/` folder.
2. Build the add-on from the clone: `blender --command extension build --source-dir blender/clappereal --output-dir blender/dist` (make `blender/dist` first). In Blender: Edit ▸ Preferences ▸ Get Extensions ▸ ⌄ ▸ *Install from Disk...* and pick `blender/dist/clappereal-0.1.0.zip`.
3. File ▸ ClappeReal ▸ *Settings...*: choose your clone, and where stage 1's files go (default `Documents/ClappeReal`).
4. File ▸ ClappeReal ▸ *Set up stage 1...* once (needs [uv](https://docs.astral.sh/uv/) and git). It installs stage 1 and SAM 3D Body's code in a command window.
5. SAM 3D Body's checkpoint is gated on Hugging Face: request access at [facebook/sam-3d-body-vith](https://huggingface.co/facebook/sam-3d-body-vith), and once it is granted run `scene\.venv\Scripts\hf.exe auth login` from your clone.

Then pick File ▸ ClappeReal ▸ *Whole scene from video...* and choose a clip. Stage 1 runs beside Blender with its progress in the status bar (Esc cancels; about 5 minutes for a 6-second clip on a 6 GB card), then a new scene `<clip>_<date>` opens with a summary and `cover.jpg` (the film frame next to the same frame through `Film_Camera`, rendered with Workbench). Your other scenes are left as they are. Press Space: the mannequin and the camera follow the clip.

What to expect: the same as in Unity. The poses come straight from the motion file, so wrists and shoulders can differ slightly from Unity's, where a Humanoid clip limits each joint.

Tests: `blender --background --factory-startup --python-exit-code 1 --python blender/tests/run.py` from the clone.

## How to run

You need: Windows, Unreal Engine 5.9 with the **MetaHuman Body Tracker** plugin from Fab (installed to the engine), and a GPU with 6 GB+ of memory.

Tests (no Unreal needed): `python -m unittest discover -s unreal/ClappeReal/Plugins/ClappeReal/Content/Python/tests`

### The whole scene: video → room + character

You get one Unreal level with Sequence 1's room, Sequence 2's sized gray character standing where the performer stands and moving as they move, and `Film_Camera` following the clip's camera, plus `cover.jpg`: a film frame next to the same frame in Unreal.

First set up the scene tools once as in [scene/README.md](scene/README.md). Then, with Unreal Editor closed:

```powershell
.\scripts\run-scene.ps1 -Video C:\clips\shot.mp4
```

It takes about 9 minutes for a 6-second clip ([performance](docs/performance.md)): the room and the performer are read from one reconstruction of the video (about 2–3 minutes), then the editor opens, sizes and animates the character, builds the level, renders the cover and closes. Open `MAP_<clip>_combined` in `Content/ClappeReal/<clip>_<date>_combined/` and press **Simulate**; the cover is in `unreal/ClappeReal/Saved/ClappeReal/<clip>_<date>_combined/`.

- **Best input:** an interior with the floor in view and one performer, as for Sequences 1 and 2.
- The character stands on the floor under the performer's ankles, or under their hips in a waist-up shot, at the first analysed frame that shows them. It faces the way the performer's shoulders face over the clip. If the performer isn't found, it stands 3 m in front of the camera, facing it, and a warning says so.
- The room is boxes only, as in Sequence 1: a seated performer's legs can sink into the box of the bench they sit on.

### Sequence 1: video → scene blockout

You get an Unreal level with untextured, named boxes for the floor, the walls, the windows and doors, and the furniture, in metres, and a `Film_Camera` that follows the camera of the clip. Seen through `Film_Camera`, the boxes sit on the furniture in the video, so you can block out a game level or a shot from a film reference.

First set up the scene tools once as in [scene/README.md](scene/README.md). Then, with Unreal Editor closed:

```powershell
.\scripts\run-sequence1.ps1 -Video C:\clips\room.mp4
```

It takes about 2 minutes for a 6-second clip ([performance](docs/performance.md)): the room is read from the video first, then the editor opens, builds the level and closes. Open `MAP_<clip>_scene` in `Content/ClappeReal/<clip>_<date>_scene/` and play `LS_<clip>_scene`.

- **Best input:** an interior with the floor in view and a mostly steady camera. Without a visible floor the run stops with "No floor found" and the editor isn't opened.
- Nothing is placed behind or beside the camera, and no object is invented: only what the video shows.
- A box the camera saw only in part is completed (down to the floor, a minimum depth), and its name ends in `_estimated`.
- Parts whose box doesn't line up with the video are listed as warnings at the end.

### Sequence 2: video → sized character

You get the Sequence 3 body animation on a gray mannequin whose bones are lengthened to the performer's measured thighs, shins, arms, spine and shoulders, with a gray head that carries the performer's face animation. The same animation is also exported onto the plain mannequin, so you can retarget either one.

First set up the scene tools once as in [scene/README.md](scene/README.md). Then, with Unreal Editor closed:

```powershell
.\scripts\run-sequence2.ps1 -Video C:\clips\take.mp4
```

It takes about 10 minutes for a 6-second clip ([performance](docs/performance.md)): the performer is measured from the video first (about 3 minutes), then the editor opens, sizes the mannequin, solves body and face, builds the level and closes. Open `MAP_<clip>_character` in `Content/ClappeReal/<clip>_<date>_character/`, press **Simulate** (the head follows the body only while the world runs) and the sequence plays.

- **Best input:** one person, the whole body in frame, facing the camera. Without a person the run stops with "No person found" and the editor isn't opened.
- Lengths are estimated: each is used only if it was seen on enough frames, agreed from frame to frame, matched the other side of the body and is within 0.7–1.4× the mannequin's. The rest keep the mannequin's length, and the end of the run lists which. Neck and hip width are measured but not applied yet.
- If fewer than half of the frames show the face, the head is left still and a warning says so.
- With more than one person in the clip, the largest is measured and a warning says so; use a shot where the performer is the main figure.

### Sequence 3: video → body animation

With Unreal Editor closed, in PowerShell:

```powershell
.\scripts\run-sequence3.ps1 -Video C:\clips\scene.mp4
```

The editor opens, processes the video (about 6 minutes for a 6-second clip on a 6 GB laptop GPU; see [performance](docs/performance.md)) and closes. Then open the `unreal/ClappeReal/ClappeReal.uproject` project, open the `MAP_<clip>` level in `Content/ClappeReal/<clip>_<date>/` and play the `LS_<clip>` sequence. The character is a plain UE mannequin (`SKM_UEFN_Body`). The animation (`A_<clip>`) is on its standard skeleton, so you can retarget it to your own character. To export onto another Skeletal Mesh, pass `-Target`, e.g. `-Target /MetaHumanBodyTracker/SKM_Body` for the MetaHuman body skeleton (headless body).

If the editor is already open, type this in the Python line of the Output Log:

```
py clappereal_sequence3.py --video "C:/clips/scene.mp4"
```

**Best input:** the whole body in frame. Body parts that leave the frame aren't tracked: if the legs are cut off while the person walks, the character's legs stay still and it only slides forward.

## Long-term goal

We want to rebuild the look, motion and surroundings of the person in the video in a single 3D scene. Keeping the recorded performance, the user should be able to swap the character, move the camera to another angle and adjust the lighting.

## Screenshots

Results on the test clip (*The Matrix Reloaded*, Seraph's test) and a film clip; the film frames are shown for comparison only.

**The whole scene.** `run-scene.ps1`'s cover: film frame 3 next to the same frame in Unreal through `Film_Camera`, with the room's boxes and the gray character where Seraph sits:

![The whole scene: a film frame next to the Unreal level with the room's boxes and the gray character](assets/screenshots/combined-scene-cover.jpg)

**Sequence 1 · scene blockout.** The floor, the back wall, the window, two benches and the table, as boxes drawn over the film:

![Sequence 1: the blockout boxes drawn over four frames of the clip](assets/screenshots/sequence1-blockout-on-film.jpg)

The same boxes in Unreal, seen through `Film_Camera` and laid over the film:

![Sequence 1: the Unreal level through Film_Camera over the film, frames 4 and 80](assets/screenshots/sequence1-unreal-vs-film.jpg)

**Sequence 2 · sized character.** What was measured from the clip (green: used; red: the mannequin's length is kept):

![Sequence 2: measured joints and segment lengths on a frame of the clip](assets/screenshots/sequence2-measurement.jpg)

Bone sizing: the plain mannequin (left) and one with longer thighs and upper arms (right), skin stretched with the bones:

![Sequence 2: the plain mannequin next to a sized one](assets/screenshots/sequence2-sized-mannequin.jpg)

The character in Unreal, sitting like the performer in the source video beside it:

![Sequence 2: the gray character in Unreal next to the playing source video](assets/screenshots/sequence2-character-in-unreal.jpg)

**Sequence 3 · body animation.** On a film clip (*Parasite*, see [film tests](docs/film-tests.md)): the plain mannequin moving like the performer, next to the same film frames:

![Sequence 3: film frames 10 and 82 next to the animated mannequin in Unreal](assets/screenshots/sequence3-body-animation.jpg)


