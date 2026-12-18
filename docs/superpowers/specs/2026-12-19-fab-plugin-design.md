# ClappeReal on Fab — design

## Intent

Unreal users should find ClappeReal on Fab and install it with one click, without cloning the GitHub repo. The listing is
**free** (the code is MIT on GitHub already). Success: a zip that Fab accepts and builds, and a plugin that, installed
from that zip into an empty Unreal 5.9 project, can set up stage 1 and run *Whole scene from video* end to end.

## Goals

- A Fab-valid **code plugin**: `.uplugin`, `Source/` with one C++ editor module, `Content/`, `Config/`, `Resources/`
  (Fab: "Code Plugins must contain at least one code module"; Fab compiles it per engine version).
- **Self-contained**: the plugin carries stage 1's source (`scene/`, about 300 KB, no `.venv`, no `vendor/`) and the
  PowerShell scripts. *Set up stage 1* installs from them; no clone and no folder setting are needed.
- A build script that produces the upload zip and checks it the way Fab will: `RunUAT BuildPlugin` against UE 5.9.
- Listing material: description, requirements, third-party declaration, documentation link, engine screenshots.

## Non-goals

- Paid features, licensing or a different feature set from GitHub.
- Engine versions we have not tested: 5.9 only. Win64 only (stage 1 and the scripts are Windows-only).
- Shipping model weights or Python packages inside the plugin: they are downloaded at setup, as today.

## Anti-goals

- Breaking the developer path: a clone with the plugin in `unreal/ClappeReal/Plugins/` must keep working as it does
  now (the folder found next to the plugin, or chosen in Settings, wins).
- Film frames in the listing or the repo.

## Constraints (found)

- Fab installs plugins under the engine folder (`Engine/Plugins/Marketplace/`), which is usually not writable, so
  stage 1's `.venv` and `vendor/` cannot live inside the plugin.
- Today the plugin locates stage 1 through a "folder" that must hold `scene/` and `scripts/`
  (`plugin_settings.default_folder`, `check_folder`, `script`, `python_exe`); the scripts find Python as
  `..\scene\.venv` relative to themselves and take `-Project`/`-Engine` from the plugin.
- Third-party code must be declared on the listing; Python third-party code would go in `Content/Python/Lib/site-packages`
  (we ship none). Models downloaded at setup: SAM 3D Body (SAM License: commercial use allowed, trade-control and
  military-use restrictions, gated on Hugging Face), SAM 2.1, MapAnything (Apache), Grounding DINO, ViTPose (Apache).
- The MetaHuman plugins stay dependencies (Epic's own).
- The Fab seller account, the listing form and the upload are the user's; we prepare everything up to that.

## Approaches

1. **Self-contained plugin with a bundled stage-1 kit** (chosen). The plugin ships `scene/` source and `scripts/` in
   `Content/Stage1/`; setup copies that kit to a writable folder `%LOCALAPPDATA%\ClappeReal\stage1-<version>` and runs
   `uv sync` and the SAM 3D Body clone there. That folder then is "the folder". One install, works from Fab.
2. *Plugin that asks for a GitHub clone.* No code changes beyond the C++ module, but a Fab buyer would have to clone a
   repo and point Settings at it; it fails "products must be complete" in spirit and the user's why.
3. *Setup downloads stage 1 from GitHub at a pinned tag.* Smaller zip, but the plugin and stage 1 can drift, it needs
   git and network for code too, and Fab reviewers see a plugin that fetches code at runtime.

## The design

- **C++ module** `ClappeRealEditor` (Type Editor, LoadingPhase Default, Win64): on startup it checks that
  `PythonScriptPlugin` is loaded and logs a clear error with what to do if not. The menu stays in Python.
- **.uplugin**: version 1.0.0, `EngineVersion` 5.9.0, `SupportedTargetPlatforms` Win64, Modules entry, CreatedBy /
  CreatedByURL / DocsURL / SupportURL, Icon128 in `Resources/`, `IsBetaVersion` false only after the end-to-end check.
- **Stage-1 kit** generated at build time (not committed twice): `Content/Stage1/scene/` (pyproject, uv.lock, the
  package; no `.venv`, `vendor`, caches, tests) and `Content/Stage1/scripts/`.
- **Folder resolution**: the setting, else the clone next to the plugin, else the installed kit in local app data.
  *Set up stage 1* with no clone copies the kit there first (replacing an older copy of the same version), then runs
  the same setup commands as now. Settings shows which folder is in use.
- **Build script** `scripts/build-fab-plugin.ps1`: assemble `dist/fab/ClappeReal/` (plugin + kit), run
  `RunUAT BuildPlugin -Plugin=... -Package=... -TargetPlatforms=Win64` for UE 5.9, run the plugin's Python tests, and zip
  the source plugin (no Binaries/Intermediate) as `dist/ClappeReal-1.0.0-fab.zip`. `dist/` is gitignored.
- **End-to-end check**: install the built plugin into a fresh empty 5.9 project in `local/`, open it, set up stage 1
  from the kit, run *Whole scene from video* on seraph.
- **Listing doc** `docs/fab-listing.md`: title, short and long description, technical details (Win64, UE 5.9, NVIDIA
  GPU with 6 GB, uv, Hugging Face access), third-party declaration with licences, links. Screenshots from the engine
  only. README gets an "Install from Fab" line.

## Left to the builder

Exact log text, the icon (a simple generated 128×128 PNG is fine), file layout inside the module, how the kit copy is
versioned on disk, and how the build script finds the engine (`UE_5_9_ROOT`, else `~/Epic Games/UE_5.9`, as the
scripts already do).
