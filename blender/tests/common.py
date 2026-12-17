import json
import os
import shutil
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURE = os.path.join(REPO, "unity", "com.clappereal.unity", "Tests", "Editor", "Data", "out")


def fixture_copy(edit=None) -> str:
    """A temp copy of the Unity fixture's out/ folder; edit(name -> dict) may change the JSON files."""
    d = tempfile.mkdtemp(prefix="clappereal_")
    for name in ("scene.json", "motion.json"):
        shutil.copy(os.path.join(FIXTURE, name), d)
    os.makedirs(os.path.join(d, "character"))
    shutil.copy(os.path.join(FIXTURE, "character", "character.json"), os.path.join(d, "character"))
    if edit:
        for name in ("scene.json", "motion.json"):
            path = os.path.join(d, name)
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            data = edit(name, data)
            if data is None:
                os.remove(path)
            else:
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
    return d
