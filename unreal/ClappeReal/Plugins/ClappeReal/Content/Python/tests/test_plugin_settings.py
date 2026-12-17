import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal import plugin_settings as ps  # noqa: E402


def _touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").close()


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.plugin = os.path.join(self.root, "unreal", "P", "Plugins", "ClappeReal")
        os.makedirs(self.plugin)
        self.file = os.path.join(self.root, "proj", "Saved", "Config", "ClappeReal.json")

    def tearDown(self):
        self.tmp.cleanup()

    def _repo(self):
        _touch(os.path.join(self.root, "scene", "pyproject.toml"))
        _touch(os.path.join(self.root, "scripts", "run-scene.ps1"))

    def test_round_trip(self):
        s = ps.Settings(folder="C:/clappe", mode="restart")
        ps.save(self.file, s)
        self.assertEqual(ps.load(self.file, self.plugin), s)

    def test_missing_file_gives_defaults(self):
        self._repo()
        s = ps.load(self.file, self.plugin)
        self.assertEqual(s.mode, "auto")
        self.assertEqual(s.folder, ps.default_folder(self.plugin))

    def test_corrupt_settings_fall_back_to_defaults(self):
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w") as fh:
            fh.write("{not json")
        self.assertEqual(ps.load(self.file, self.plugin).mode, "auto")

    def test_unknown_mode_falls_back_to_auto(self):
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w") as fh:
            fh.write('{"mode": "fast"}')
        self.assertEqual(ps.load(self.file, self.plugin).mode, "auto")

    def test_windows_backslashes_in_folder(self):
        os.makedirs(os.path.dirname(self.file))
        for typed, want in (('C:\\Users\\me\\ClappeReal', "C:/Users/me/ClappeReal"),
                            ('C:\\tools\\new', "C:/tools/new"),
                            ('C:\\\\tools\\\\new', "C:/tools/new"),
                            ("C:/tools/new", "C:/tools/new")):
            with open(self.file, "w", encoding="utf-8") as fh:
                fh.write('{"folder": "%s", "mode": "restart"}' % typed)
            s = ps.load(self.file, self.plugin)
            self.assertEqual((s.folder, s.mode), (want, "restart"), typed)

    def test_read_error_names_the_problem(self):
        self.assertIsNone(ps.read_error(self.file))  # no file: defaults, nothing to report
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w") as fh:
            fh.write("{not json")
        self.assertIn(self.file, ps.read_error(self.file))
        with open(self.file, "w") as fh:
            fh.write('{"folder": "C:/x", "mode": "auto"}')
        self.assertIsNone(ps.read_error(self.file))

    def test_default_folder_in_the_repo(self):
        self._repo()
        self.assertEqual(os.path.normpath(ps.default_folder(self.plugin)), os.path.normpath(self.root))

    def test_default_folder_none_outside_the_repo(self):
        self.assertIsNone(ps.default_folder(self.plugin))

    def test_check_folder_names_the_missing_part(self):
        self.assertIn("ClappeReal folder", ps.check_folder(None))
        self._repo()
        self.assertIn("Set up stage 1", ps.check_folder(self.root))
        _touch(ps.python_exe(self.root))
        self.assertIsNone(ps.check_folder(self.root))
        os.remove(os.path.join(self.root, "scripts", "run-scene.ps1"))
        self.assertIn("scripts", ps.check_folder(self.root))

    def test_paths(self):
        self.assertEqual(os.path.normpath(ps.python_exe("C:/c")), os.path.normpath("C:/c/scene/.venv/Scripts/python.exe"))
        self.assertEqual(os.path.normpath(ps.script("C:/c", "scene")), os.path.normpath("C:/c/scripts/run-scene.ps1"))
        self.assertEqual(os.path.normpath(ps.script("C:/c", "room")), os.path.normpath("C:/c/scripts/run-sequence1.ps1"))
        self.assertEqual(os.path.normpath(ps.script("C:/c", "character")), os.path.normpath("C:/c/scripts/run-sequence2.ps1"))
        self.assertEqual(os.path.normpath(ps.script("C:/c", "animation")), os.path.normpath("C:/c/scripts/run-sequence3.ps1"))


if __name__ == "__main__":
    unittest.main()
