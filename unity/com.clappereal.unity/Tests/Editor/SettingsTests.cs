using System.IO;
using NUnit.Framework;

namespace ClappeReal.Editor.Tests
{
    public class SettingsTests
    {
        string dir;

        [SetUp] public void MakeDir() { dir = Path.Combine(Path.GetTempPath(), "clappereal_settings_" + Path.GetRandomFileName()); Directory.CreateDirectory(dir); }
        [TearDown] public void RemoveDir() => Directory.Delete(dir, true);

        [Test]
        public void Load_MissingFile_GivesNullFolder() => Assert.IsNull(Settings.Load(dir).Folder);

        [Test]
        public void Load_BackslashPath()
        {
            File.WriteAllText(Path.Combine(dir, "ClappeReal.json"), "{\"folder\": \"C:\\tools\\new\"}");
            Assert.AreEqual("C:/tools/new", Settings.Load(dir).Folder);
            File.WriteAllText(Path.Combine(dir, "ClappeReal.json"), "{\"folder\": \"C:\\\\Users\\\\me\\\\ClappeReal\"}");
            Assert.AreEqual("C:/Users/me/ClappeReal", Settings.Load(dir).Folder);
        }

        [Test]
        public void Load_Corrupt_GivesDefaults()
        {
            File.WriteAllText(Path.Combine(dir, "ClappeReal.json"), "{not json");
            Assert.IsNull(Settings.Load(dir).Folder);
        }

        [Test]
        public void SaveThenLoad_KeepsNonAsciiFolder()
        {
            new Settings { Folder = "C:/Klipler/çekim [1]" }.Save(dir);
            Assert.AreEqual("C:/Klipler/çekim [1]", Settings.Load(dir).Folder);
        }

        [Test]
        public void CheckFolder_NamesTheProblem()
        {
            StringAssert.Contains("ClappeReal folder", Settings.CheckFolder(null));
            StringAssert.Contains("ClappeReal folder", Settings.CheckFolder(Path.Combine(dir, "nope")));
            StringAssert.Contains("scene", Settings.CheckFolder(dir));
            Directory.CreateDirectory(Path.Combine(dir, "scene"));
            File.WriteAllText(Path.Combine(dir, "scene", "pyproject.toml"), "");
            StringAssert.Contains("Set up stage 1", Settings.CheckFolder(dir));
            Directory.CreateDirectory(Path.Combine(dir, "scene", ".venv", "Scripts"));
            File.WriteAllText(Path.Combine(dir, "scene", ".venv", "Scripts", "python.exe"), "");
            Assert.IsNull(Settings.CheckFolder(dir));
        }
    }
}
