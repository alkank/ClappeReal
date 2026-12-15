# ClappeReal scene (Sequence 1 stage 1)

Turns a short interior film clip into `scene.json`: a metric blockout (floor, walls, openings, furniture boxes) and the film camera. Unreal builds the level from it (see the main README).

## Setup

Needs Windows, an NVIDIA GPU with 6 GB+ and [uv](https://docs.astral.sh/uv/). From the repo root:

```powershell
uv sync --project scene --locked   # creates scene/.venv with the exact versions in scene/uv.lock
```

The first run downloads about 6 GB of models (MapAnything, Grounding DINO, SAM 2.1; all Apache 2.0) to the Hugging Face cache.

## Run

Close Unreal Editor first (both need the GPU).

```powershell
scene\.venv\Scripts\python -m clappereal_scene C:\clips\scene.mp4 scene\out\scene
```

## Tests

No GPU needed:

```powershell
scene\.venv\Scripts\python -m unittest discover -s scene/tests
```
