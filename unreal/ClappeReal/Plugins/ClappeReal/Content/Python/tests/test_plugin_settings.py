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
        self.assertIn("Settings", ps.check_folder(None))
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

    def _kit(self, root):
        _touch(os.path.join(root, "scene", "pyproject.toml"))
        _touch(os.path.join(root, "scripts", "run-scene.ps1"))

    def _files(self, root):
        return sorted(os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs)

    def test_plugin_version_reads_uplugin(self):
        self.assertEqual(ps.plugin_version(self.plugin), "dev")
        with open(os.path.join(self.plugin, "ClappeReal.uplugin"), "w", encoding="utf-8") as fh:
            fh.write('{"FileVersion": 3, "VersionName": "1.0.0"}')
        self.assertEqual(ps.plugin_version(self.plugin), "1.0.0")

    def test_kit_dir_handles_spaces_and_non_ascii(self):
        base = r"C:\Users\Ali Çelik\AppData\Local"
        self.assertEqual(ps.kit_dir(base, "1.0.0"), os.path.join(base, "ClappeReal", "stage1-1.0.0"))

    def test_kit_source_needs_the_scene_project(self):
        self.assertIsNone(ps.kit_source(self.plugin))
        self._kit(os.path.join(self.plugin, ps.KIT_SUBDIR))
        self.assertEqual(os.path.normpath(ps.kit_source(self.plugin)),
                         os.path.normpath(os.path.join(self.plugin, "Content", "Stage1")))

    def test_install_kit_writes_outside_the_plugin(self):
        source = os.path.join(self.plugin, ps.KIT_SUBDIR)
        self._kit(source)
        before = self._files(self.plugin)
        dest = os.path.join(self.root, "appdata", "ClappeReal", "stage1-1.0.0")
        ps.install_kit(source, dest)
        self.assertEqual(self._files(self.plugin), before)
        self.assertTrue(os.path.isfile(os.path.join(dest, "scene", "pyproject.toml")))
        self.assertTrue(os.path.isfile(os.path.join(dest, "scripts", "run-scene.ps1")))

    def test_install_kit_keeps_venv_and_refreshes_code(self):
        source = os.path.join(self.plugin, ps.KIT_SUBDIR)
        self._kit(source)
        os.makedirs(os.path.join(source, "scene", "clappereal_scene"))
        with open(os.path.join(source, "scene", "clappereal_scene", "x.py"), "w") as fh:
            fh.write("new")
        dest = os.path.join(self.root, "kit")
        _touch(os.path.join(dest, "scene", ".venv", "marker"))
        _touch(os.path.join(dest, "scene", "vendor", "sam", "marker"))
        os.makedirs(os.path.join(dest, "scene", "clappereal_scene"))
        with open(os.path.join(dest, "scene", "clappereal_scene", "x.py"), "w") as fh:
            fh.write("old")
        ps.install_kit(source, dest)
        self.assertTrue(os.path.isfile(os.path.join(dest, "scene", ".venv", "marker")))
        self.assertTrue(os.path.isfile(os.path.join(dest, "scene", "vendor", "sam", "marker")))
        with open(os.path.join(dest, "scene", "clappereal_scene", "x.py")) as fh:
            self.assertEqual(fh.read(), "new")

    def test_resolve_prefers_setting_then_clone_then_kit(self):
        appdata = os.path.join(self.root, "appdata")
        kit = ps.kit_dir(appdata, "dev")
        self._kit(kit)
        self._repo()
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w") as fh:
            fh.write('{"folder": "C:/mine", "mode": "auto"}')
        self.assertEqual(ps.load(self.file, self.plugin, appdata).folder, "C:/mine")
        os.remove(self.file)
        self.assertEqual(os.path.normpath(ps.load(self.file, self.plugin, appdata).folder), os.path.normpath(self.root))
        os.remove(os.path.join(self.root, "scripts", "run-scene.ps1"))
        self.assertEqual(os.path.normpath(ps.load(self.file, self.plugin, appdata).folder), os.path.normpath(kit))
        os.remove(os.path.join(kit, "scripts", "run-scene.ps1"))
        self.assertIsNone(ps.load(self.file, self.plugin, appdata).folder)
        self._kit(os.path.join(self.plugin, ps.KIT_SUBDIR))  # not installed yet, but the plugin carries it
        self.assertEqual(os.path.normpath(ps.load(self.file, self.plugin, appdata).folder), os.path.normpath(kit))

    def test_is_kit_tells_the_installed_kit_from_a_clone(self):
        appdata = os.path.join(self.root, "appdata")
        self.assertTrue(ps.is_kit(ps.kit_dir(appdata, "dev") + os.sep, self.plugin, appdata))
        self.assertFalse(ps.is_kit(self.root, self.plugin, appdata))
        self.assertFalse(ps.is_kit(None, self.plugin, appdata))
        self.assertFalse(ps.is_kit(self.root, self.plugin, None))

    def test_stored_older_kit_moves_to_the_current_kit(self):
        appdata = os.path.join(self.root, "appdata")
        old = ps.kit_dir(appdata, "1.0.0")
        self._kit(old)
        self._kit(os.path.join(self.plugin, ps.KIT_SUBDIR))
        with open(os.path.join(self.plugin, "ClappeReal.uplugin"), "w", encoding="utf-8") as fh:
            fh.write('{"VersionName": "1.1.0"}')
        ps.save(self.file, ps.Settings(folder=old, mode="auto"))  # saved by Settings under 1.0.0
        self.assertEqual(os.path.normpath(ps.load(self.file, self.plugin, appdata).folder),
                         os.path.normpath(ps.kit_dir(appdata, "1.1.0")))

    def test_stored_older_kit_kept_when_the_plugin_has_no_kit(self):
        appdata = os.path.join(self.root, "appdata")
        old = ps.kit_dir(appdata, "1.0.0")
        ps.save(self.file, ps.Settings(folder=old, mode="auto"))
        self.assertEqual(os.path.normpath(ps.load(self.file, self.plugin, appdata).folder), os.path.normpath(old))

    def test_no_folder_without_a_kit_names_the_clone_setting(self):
        self.assertTrue(ps.check_folder(None, has_kit=False).startswith("Set your ClappeReal clone"))
        self.assertNotIn("Set up stage 1", ps.check_folder(None, has_kit=False))

    def test_no_folder_message_names_setup_first(self):
        self.assertTrue(ps.check_folder(None).startswith("Run Tools > ClappeReal > Set up stage 1"))


if __name__ == "__main__":
    unittest.main()
