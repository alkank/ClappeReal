# ClappeReal for Blender: design

## Intent

ClappeReal turns a short film clip into an editable scene: the room as gray boxes, a gray character sized to the
performer and moving as they move, the film camera, and a cover image (film frame next to the same frame in the
engine). It exists in Unreal (plugin) and Unity (package). This project brings the same result to **Blender users**,
reusing stage 1 unchanged, including the engine-neutral `motion.json` that was made for Unity "and the later Blender
version".

## Goals

- A Blender add-on with a menu (user's choice: "Blender add-on olsun, menüyle"): **File ▸ ClappeReal** with
  *Whole scene from video...*, *Set up stage 1...*, *Settings...*. One run produces, in a new Blender scene:
  - the room from `scene.json` as gray boxes, in a `Room` collection;
  - a gray humanoid mannequin sized from `character.json` and `motion.json`'s `hip_height_m`, playing the motion;
  - `Film_Camera` following the clip's camera with the clip's field of view, set as the scene's active camera;
  - the scene's frame range and fps set to the shot, so Space plays it;
  - `cover.jpg`: film frame | the same frame rendered in Blender;
  - a summary (measurements, warnings, timings), like Unity's.
- Same behaviour as the Unity package wherever Blender allows it, so the three engines give the same scene.

## Non-goals (this version)

- Retargeting the motion onto other rigs (Rigify, Mixamo, MetaHuman). The motion plays on ClappeReal's own mannequin.
- Face animation, fingers, textures.
- Room-only or character-only entries.
- Publishing to the Blender Extensions platform (a zip from the repo is enough for now).
- macOS / Linux (stage 1 is Windows-only today).

## Anti-goals

- Changing stage 1's outputs or breaking the Unreal or Unity paths and their tests.
- Freezing Blender's window while stage 1 runs (several minutes).
- Committing film clips or frames.

## Constraints

- Windows, 6 GB GPU, 16 GB RAM; Blender 5.3 (installed). Stage 1 needs about 5.6 GB of GPU at its peak; Blender's
  idle viewport must stay small beside it, as Unity's did.
- Blender's own Python runs the add-on: no third-party packages beyond what Blender bundles (numpy is bundled).
  Stage 1 keeps running in its own `scene/.venv` as a child process.
- Scene axes (x right, y forward, z up, metres) are Blender's axes: no handedness conversion, unlike Unity.
- Hugging Face access for SAM 3D Body: the add-on explains it, never logs in for the user.

## Approaches considered

1. **Add-on with a menu that runs stage 1 and builds the scene (chosen by the user).** Same experience as Unreal and
   Unity; most work (a non-blocking runner inside Blender).
2. **Command line producing a `.blend`.** `run-blender.ps1 clip.mp4` runs stage 1 and a headless Blender build; the
   user opens the file. Quicker to make, no in-Blender menu.

## Design

### Packaging

- Source in `blender/clappereal/` as a Blender extension (`blender_manifest.toml`, id `clappereal`, Blender ≥ 5.0).
  `blender --command extension build` makes the zip; the README tells users to install it with Edit ▸ Preferences ▸
  Add-ons ▸ *Install from Disk*.
- Code split so the math has no `bpy` import where possible (readers, axis-free math, summary text, argument quoting
  and folder names), tested headless with `blender --background --factory-startup --python <tests runner>`; the
  `bpy` parts get headless tests too (build a scene from a fixture `out/` folder and check objects, keys and frame
  range).

### Settings

- Add-on preferences: **ClappeReal folder** (the clone; same check as Unity's `CheckFolder`: `scene/pyproject.toml`,
  `scene/.venv/Scripts/python.exe`) and **output folder** (default `Documents/ClappeReal`). *Settings...* opens the
  add-on's preferences.
- *Set up stage 1...*: same as Unity: needs `uv` and `git` on PATH, opens a command window that runs `uv sync
  --locked` and clones SAM 3D Body at the same commit, then a dialog about the Hugging Face access request and
  `hf auth login`.

### Run

- *Whole scene from video...* opens a file browser (video files: mp4, mov, mkv, avi), then starts stage 1
  (`python -m clappereal_scene.combined <video> <outDir> --motion`) as a child process with UTF-8 forced and the log
  written to `outDir/stage1.log`.
- A modal operator with a timer polls the process twice a second: Blender stays usable; progress (elapsed time and
  the log's last line) shows in the status bar; **Esc** cancels (kills the process tree, deletes `outDir`). One run at
  a time.
- `outDir` = `<output folder>/<stem>_<yyyyMMdd_HHmmss>` with the same ASCII stem rule as Unity.
- Failure (non-zero exit or `ok: false`): a pop-up with the error and the log's last 15 lines. A motion failure
  reported as the `motion_failed` warning still builds the room and camera (as in Unity).

### Build

- A new Blender scene named `<stem>_<date>` (the user's current scenes are untouched), made the active scene.
- **Room:** one cube per part of `scene.json`, sized and rotated as in Unity (minus the axis swap), gray material,
  in a `Room` collection, plus a sun.
- **Film_Camera:** location, rotation and focal length keyed at the camera keys, or at every motion frame lowered by
  `floor_offset` when the motion has it (Unity's rule); sensor size from `scene.json`. Blender cameras look down their
  local -Z, so the scene's camera rotation gets a fixed correction (builder derives it and tests it with a point
  projected both ways).
- **Character:** an armature built in code in a T-pose facing +y, with the 21 bones of `motion.json`, segment lengths
  from Unity's mannequin table and `CharacterBuilder.Lengths` rules (measured segments from `character.json`, the rest
  scaled by `hip_height_m`); gray capsules parented to the bones (no skinning). The motion is keyed as pose-bone
  quaternions (each bone's world rotation = delta × rest world rotation, converted to the bone's local basis) and the
  hips' location from `root`. Held (missing) frames are keyed as stage 1 writes them.
- Frame range = the shot, mapped so Blender frame 1 is `shot[0]`; scene fps = clip fps (fractional rates through
  `fps_base`).
- Saved state: the build does not save the `.blend`; the user saves where they want.

### Cover and summary

- **Cover:** render `Film_Camera` at the cover frame (`performer.frame` or `shot[0]`) at the film's size with the
  Workbench engine (fast, needs no lights, looks like the gray Unity cover) to `outDir/blender_view.png`, then stage 1's
  `clappereal_scene.cover` makes `cover.jpg`. A failure adds a warning; the run goes on.
- **Summary:** the same lines as Unity's `Jobs.SummaryText` (warnings in words, measured height, cover path, timings,
  scene name), shown in a pop-up and printed to the console, with buttons to open the cover and the stage-1 folder.

## Decisions after the builder check (designer's calls)

- **GPU beside Blender.** Measured on 2026-12-18: an idle Blender 5.3 window (factory startup) adds about 150 MB of
  GPU memory (1390 → 1544 MiB of 6144), far less than the Unreal editor, so stage 1 runs beside Blender with no
  restart mode. Before starting, the add-on reads free GPU memory (`nvidia-smi`); under 5 GB free it warns ("close
  other GPU apps") and lets the user go on or stop. RAM failures (os error 1455) end in the normal failure pop-up with
  the log's last lines; the README repeats the "close memory-hungry apps" advice from the Unreal section.
- **Pose reference.** `motion.json` is the reference, not Unity's mannequin: Blender keys the file's rotations
  directly. Unity converts through Humanoid muscles, which clamp some joints, so wrists, shoulders and spine twist can
  differ slightly between the two engines; the cover comparison with Unity is by eye for placement and overall pose,
  and the difference is noted in the docs.

## Acceptance

- Unit and headless build tests pass (`blender --background`), and stage 1's suite stays green.
- On `seraph_test.mp4` the Blender cover lines up like Unity's (`local/showcase/unity_cover_seraph.jpg`) by eye; runs
  on parasite, bane and dune finish or end in a clear message; times go in `docs/performance.md`.
- README and README.tr get a Blender section.

## Left to the builder

- The camera rotation correction, the exact pose-bone conversion, file layout inside `blender/clappereal/`, how the
  headless test runner finds the fixtures (Unity's `Tests/Editor/Data/out/` fixture is reused).
