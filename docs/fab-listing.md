# ClappeReal on Fab: listing text

Copy into the Fab listing form. Category: **Tools & Plugins**. Price: **free**. Engine: **5.9**. Platform: **Win64**.
Upload: `dist\ClappeReal-<version>-fab.zip` from `scripts\build-fab-plugin.ps1`.

## Title

ClappeReal: film clip to editable scene

## Short description

Turn a short film clip into an editable Unreal level: a gray box room, a character sized to the performer and moving
like them, and the film camera.

## Long description

ClappeReal reads a short clip (a single shot, a few seconds) and builds a blockout of it in your project:

- **The room**: floor, walls and the main objects as gray boxes you can move, resize and replace.
- **The character**: a gray character with the performer's height and proportions, standing where they stand, with
  their body animation as a Level Sequence.
- **The camera**: a CineCamera that follows the film camera, so the level lines up with the shot.
- **A cover image**: the film frame next to the same frame in Unreal, to check the match at a glance.

Pick Tools ▸ ClappeReal ▸ *Whole scene from video...*, choose a clip and the level opens when it is built, with a
summary of what was measured and any warnings. *Room*, *Character* and *Animation* run each part on its own.

How it works: stage 1 runs open models on your GPU (depth and camera reconstruction, detection, segmentation and pose)
and writes the room, the character's measurements and the camera path; the plugin then builds the level, sizes the
character and records the animation with MetaHuman Body Tracker.

Limits: one person, one shot, no cuts. The room is a blockout, not a textured set. Fast motion, heavy occlusion or a
performer leaving the frame lowers the animation quality; the summary says when joints were missing.

## Technical details

- Unreal Engine 5.9, Windows 64-bit, editor only.
- NVIDIA GPU with 6 GB or more (stage 1 needs about 4.7 GB), 16 GB RAM (about 5 GB free while the models load).
- [uv](https://docs.astral.sh/uv/) and git, for *Set up stage 1*.
- About 6 GB of models and a few GB of Python packages download at setup and on the first run, into
  `%LOCALAPPDATA%\ClappeReal` and the user's model cache. Setup writes nothing inside the engine or plugin folders.
- Engine plugins it turns on: Python Editor Script Plugin, Editor Scripting Utilities, MetaHuman, MetaHuman Character,
  Capture Manager, Media Plate. **MetaHuman Body Tracker** must be installed from Fab.
- Code module: `ClappeRealEditor` (Editor, Win64). The menu is Python (`Content/Python`).
- Documentation: https://github.com/alkank/ClappeReal (README, "Install as a plugin").
- Support: https://github.com/alkank/ClappeReal/issues

## Third-party software

ClappeReal's own code is MIT. It bundles no third-party code, models or libraries. *Set up stage 1* and the first run
download these from their publishers:

| Software | Use | Licence |
|---|---|---|
| MapAnything code and model (Meta, Apache variant) | depth and camera reconstruction | Apache-2.0 |
| SAM 2.1 (Meta) | segmentation | Apache-2.0 |
| Grounding DINO (IDEA Research) | object and person detection | Apache-2.0 |
| ViTPose (usyd-community) | body keypoints | Apache-2.0 |
| PyTorch, torchvision | model runtime | BSD-3-Clause |
| Hugging Face Transformers, timm | model loading | Apache-2.0 |
| PyTorch Lightning, yacs | model configuration | Apache-2.0 |
| OmegaConf, RoMa | configuration, rotations | BSD-3-Clause |
| NumPy | arrays | BSD-3-Clause |
| einops, braceexpand | tensor and path helpers | MIT |
| Open3D | geometry | MIT |
| OpenCV | video and images | Apache-2.0 |

These are stage 1's direct dependencies (`scene/pyproject.toml`); their own dependencies are installed by uv from
`scene/uv.lock`.

## Screenshots

Engine views only, no film frames: the built level with the gray room and character, the Level Sequence playing
through Film_Camera, the Tools ▸ ClappeReal menu and the summary window.
