"""The plugin's settings, kept in <project>/Saved/Config/ClappeReal.json. No unreal import."""
import json
import os
from dataclasses import asdict, dataclass

MODES = ("auto", "keep_open", "restart")
SCRIPTS = {"scene": "run-scene.ps1", "room": "run-sequence1.ps1", "character": "run-sequence2.ps1",
           "animation": "run-sequence3.ps1"}


@dataclass
class Settings:
    folder: str | None  # the ClappeReal checkout: holds scene/ (stage 1) and scripts/
    mode: str


def default_folder(plugin_dir: str):
    """The checkout the plugin sits in (<repo>/unreal/<project>/Plugins/ClappeReal), or None."""
    root = os.path.normpath(os.path.join(plugin_dir, "..", "..", "..", ".."))
    if os.path.isfile(os.path.join(root, "scene", "pyproject.toml")) and os.path.isfile(
            os.path.join(root, "scripts", SCRIPTS["scene"])):
        return root
    return None


def _read(path: str) -> dict:
    """The file as a dict. Windows paths are typed by hand here, so any backslash (C:\\x or C:\\\\x) is read as /."""
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    loaded = json.loads(text.replace("\\\\", "/").replace("\\", "/"))
    if not isinstance(loaded, dict):
        raise ValueError("not a JSON object")
    return loaded


def read_error(path: str):
    """Why the settings file can't be read (so the defaults are used), or None if it is fine or missing."""
    if not os.path.isfile(path):
        return None
    try:
        _read(path)
    except (OSError, ValueError) as e:
        return f"Couldn't read {path} ({e}); using the defaults."
    return None


def load(path: str, plugin_dir: str) -> Settings:
    """Never raises: a missing or broken file gives the defaults."""
    try:
        data = _read(path)
    except (OSError, ValueError):
        data = {}
    folder = data.get("folder") if isinstance(data.get("folder"), str) and data.get("folder") else None
    mode = data.get("mode") if data.get("mode") in MODES else "auto"
    return Settings(folder=folder or default_folder(plugin_dir), mode=mode)


def save(path: str, s: Settings) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(asdict(s), fh, indent=2, ensure_ascii=False)


def python_exe(folder: str) -> str:
    return os.path.join(folder, "scene", ".venv", "Scripts", "python.exe")


def script(folder: str, kind: str) -> str:
    return os.path.join(folder, "scripts", SCRIPTS[kind])


def check_folder(folder):
    """Why stage 1 can't run from this folder, or None when it can."""
    if not folder or not os.path.isdir(folder):
        return "Set the ClappeReal folder (your clone of the ClappeReal repo) in Tools > ClappeReal > Settings."
    if not os.path.isfile(os.path.join(folder, "scripts", SCRIPTS["scene"])):
        return f"No ClappeReal scripts folder in {folder}. Is the ClappeReal folder setting your clone of the repo?"
    if not os.path.isfile(python_exe(folder)):
        return "Stage 1 is not set up yet: run Tools > ClappeReal > Set up stage 1."
    return None
