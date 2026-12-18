"""The plugin's settings, kept in <project>/Saved/Config/ClappeReal.json. No unreal import."""
import json
import os
import shutil
from dataclasses import asdict, dataclass

MODES = ("auto", "keep_open", "restart")
SCRIPTS = {"scene": "run-scene.ps1", "room": "run-sequence1.ps1", "character": "run-sequence2.ps1",
           "animation": "run-sequence3.ps1"}


KIT_SUBDIR = os.path.join("Content", "Stage1")  # the stage-1 kit the Fab build puts in the plugin
KEEP = {".venv", "vendor"}  # what setup made in an installed kit: never replaced by a newer copy


@dataclass
class Settings:
    folder: str | None  # holds scene/ (stage 1) and scripts/: a ClappeReal clone or the installed kit
    mode: str


def default_folder(plugin_dir: str):
    """The checkout the plugin sits in (<repo>/unreal/<project>/Plugins/ClappeReal), or None."""
    root = os.path.normpath(os.path.join(plugin_dir, "..", "..", "..", ".."))
    if os.path.isfile(os.path.join(root, "scene", "pyproject.toml")) and os.path.isfile(
            os.path.join(root, "scripts", SCRIPTS["scene"])):
        return root
    return None


def plugin_version(plugin_dir: str) -> str:
    """VersionName from ClappeReal.uplugin, or "dev"."""
    try:
        with open(os.path.join(plugin_dir, "ClappeReal.uplugin"), encoding="utf-8-sig") as fh:
            version = json.load(fh).get("VersionName")
    except (OSError, ValueError, AttributeError):
        return "dev"
    return version if isinstance(version, str) and version else "dev"


def kit_source(plugin_dir: str):
    """The stage-1 kit the plugin carries, or None (a clone's plugin carries none)."""
    source = os.path.join(plugin_dir, KIT_SUBDIR)
    return source if os.path.isfile(os.path.join(source, "scene", "pyproject.toml")) else None


def kit_dir(local_appdata: str, version: str) -> str:
    """Where setup installs the kit: writable, unlike an engine's Marketplace plugin folder."""
    return os.path.join(local_appdata, "ClappeReal", f"stage1-{version}")


def install_kit(source: str, dest: str) -> None:
    """Copy scene/ and scripts/ from the plugin's kit to dest. Code is replaced; .venv and vendor stay."""
    for part in ("scene", "scripts"):
        src, out = os.path.join(source, part), os.path.join(dest, part)
        os.makedirs(out, exist_ok=True)
        for name in os.listdir(out):
            if name in KEEP:
                continue
            old = os.path.join(out, name)
            shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
        shutil.copytree(src, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", *KEEP))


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


def is_kit(folder, plugin_dir: str, local_appdata) -> bool:
    """Whether folder is where this plugin version's kit is installed (not a clone)."""
    if not folder or not local_appdata:
        return False
    norm = lambda p: os.path.normcase(os.path.normpath(p))
    return norm(folder) == norm(kit_dir(local_appdata, plugin_version(plugin_dir)))


def _older_kit(folder, local_appdata) -> bool:
    """Whether folder is a kit some plugin version installed (%LOCALAPPDATA%/ClappeReal/stage1-*)."""
    if not folder or not local_appdata:
        return False
    norm = lambda p: os.path.normcase(os.path.normpath(p))
    return norm(os.path.dirname(norm(folder))) == norm(os.path.join(local_appdata, "ClappeReal")) and \
        os.path.basename(norm(folder)).startswith("stage1-")


def _installed_kit(plugin_dir: str, local_appdata):
    """The kit folder when it is installed, or when the plugin carries a kit to install there; else None."""
    if not local_appdata:
        return None
    kit = kit_dir(local_appdata, plugin_version(plugin_dir))
    if os.path.isfile(os.path.join(kit, "scripts", SCRIPTS["scene"])) or kit_source(plugin_dir):
        return kit
    return None


def load(path: str, plugin_dir: str, local_appdata=None) -> Settings:
    """Never raises: a missing or broken file gives the defaults. Folder: the setting, the clone, the kit."""
    try:
        data = _read(path)
    except (OSError, ValueError):
        data = {}
    folder = data.get("folder") if isinstance(data.get("folder"), str) and data.get("folder") else None
    mode = data.get("mode") if data.get("mode") in MODES else "auto"
    if _older_kit(folder, local_appdata) and kit_source(plugin_dir):  # a Fab update: use this version's kit
        folder = None
    return Settings(folder=folder or default_folder(plugin_dir) or _installed_kit(plugin_dir, local_appdata), mode=mode)


def save(path: str, s: Settings) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(asdict(s), fh, indent=2, ensure_ascii=False)


def python_exe(folder: str) -> str:
    return os.path.join(folder, "scene", ".venv", "Scripts", "python.exe")


def script(folder: str, kind: str) -> str:
    return os.path.join(folder, "scripts", SCRIPTS[kind])


def check_folder(folder, has_kit: bool = True):
    """Why stage 1 can't run from this folder, or None when it can. has_kit: the plugin carries a stage-1 kit."""
    if not folder or not os.path.isdir(folder):
        if not has_kit:
            return "Set your ClappeReal clone (it holds scene/ and scripts/) in Tools > ClappeReal > Settings."
        return ("Run Tools > ClappeReal > Set up stage 1, or set your ClappeReal clone in "
                "Tools > ClappeReal > Settings.")
    if not os.path.isfile(os.path.join(folder, "scripts", SCRIPTS["scene"])):
        return f"No ClappeReal scripts folder in {folder}. Is the ClappeReal folder setting your clone of the repo?"
    if not os.path.isfile(python_exe(folder)):
        return "Stage 1 is not set up yet: run Tools > ClappeReal > Set up stage 1."
    return None
