using System;
using System.IO;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace ClappeReal.Editor
{
    /// <summary>ProjectSettings/ClappeReal.json: {"folder": "&lt;the ClappeReal clone&gt;"} and nothing else.</summary>
    public class Settings
    {
        public const string FileName = "ClappeReal.json";
        public string Folder;

        /// <summary>Never throws: a missing or broken file gives the defaults. Hand-typed Windows paths are fine.</summary>
        public static Settings Load(string projectSettingsDir)
        {
            var settings = new Settings();
            try
            {
                string path = Path.Combine(projectSettingsDir, FileName);
                if (!File.Exists(path)) return settings;
                // Same rule as the Unreal plugin: backslashes in a hand-typed path become forward slashes.
                string text = File.ReadAllText(path, Encoding.UTF8).Replace("\\\\", "/").Replace("\\", "/");
                var json = JObject.Parse(text);
                string folder = (string)json["folder"];
                settings.Folder = string.IsNullOrWhiteSpace(folder) ? null : folder.Trim();
            }
            catch (Exception)
            {
                // Broken file: defaults. CheckFolder then asks the user to choose the folder again.
            }
            return settings;
        }

        public void Save(string projectSettingsDir)
        {
            Directory.CreateDirectory(projectSettingsDir);
            var json = new JObject { ["folder"] = Folder?.Replace("\\", "/") };
            File.WriteAllText(Path.Combine(projectSettingsDir, FileName), json.ToString(Formatting.Indented), new UTF8Encoding(false));
        }

        public static string Python(string folder) => Path.Combine(folder, "scene", ".venv", "Scripts", "python.exe");

        /// <summary>Null when the folder can run stage 1; otherwise what to do about it.</summary>
        public static string CheckFolder(string folder)
        {
            if (string.IsNullOrWhiteSpace(folder) || !Directory.Exists(folder))
                return "Choose your ClappeReal folder (your clone of the repo) in Tools > ClappeReal > Settings.";
            if (!File.Exists(Path.Combine(folder, "scene", "pyproject.toml")))
                return $"{folder} is not a ClappeReal folder: scene/pyproject.toml is missing.";
            if (!File.Exists(Python(folder)))
                return "Stage 1 is not set up yet: run Tools > ClappeReal > Set up stage 1.";
            return null;
        }
    }
}
