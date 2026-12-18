using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace ClappeReal.Editor
{
    /// <summary>Tools > ClappeReal: whole scene from a video, set up stage 1, settings.</summary>
    public static class Menu
    {
        public const string SamRepo = "https://github.com/facebookresearch/sam-3d-body";
        public const string SamCommit = "b5c765a0d89d789985e186d396315e7590887b94";
        public const string AccessUrl = "https://huggingface.co/facebook/sam-3d-body-vith";

        static bool running;

        static string ProjectRoot => Path.GetDirectoryName(Application.dataPath);
        static string ProjectSettingsDir => Path.Combine(ProjectRoot, "ProjectSettings");

        [MenuItem("Tools/ClappeReal/Whole scene from video...", false, 0)]
        public static void WholeScene()
        {
            if (running)
            {
                EditorUtility.DisplayDialog("ClappeReal", "A ClappeReal run is already going: wait for it to finish.", "OK");
                return;
            }
            string folder = Settings.Load(ProjectSettingsDir).Folder;
            string problem = Settings.CheckFolder(folder);
            if (problem != null)
            {
                EditorUtility.DisplayDialog("ClappeReal", problem, "OK");
                return;
            }
            string video = EditorUtility.OpenFilePanelWithFilters("Choose a film clip", "",
                new[] { "Video", string.Join(",", Jobs.VideoExtensions), "All files", "*" });
            if (string.IsNullOrEmpty(video)) return;
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            RunVideo(folder, video);
        }

        /// <summary>Stage 1, the scene, the cover and the summary for one video; one run at a time.</summary>
        public static BuildResult RunVideo(string folder, string video)
        {
            if (running) return null;
            BuildResult build = null;
            running = true;
            try
            {
                string outDir = Jobs.OutDir(ProjectRoot, video, DateTime.Now);
                if (!Stage1Runner.Run(folder, video, outDir)) return null;
                Stage1Result result = Stage1Result.Load(Path.Combine(outDir, "result.json"));
                if (!result.ok)
                {
                    EditorUtility.DisplayDialog("ClappeReal", Jobs.SummaryText(result, null, null, null), "OK");
                    return null;
                }
                build = SceneBuilder.Build(outDir, Jobs.Stem(video));
                EditorSceneManager.OpenScene(build.ScenePath, OpenSceneMode.Single);
                SceneFile scene = SceneFile.Load(Path.Combine(outDir, "scene.json"));
                string cover = Cover.Make(folder, Jobs.ClipFor(result, video), scene, build.CoverFrame, outDir, build.Warnings);
                string characterPath = Path.Combine(outDir, "character", "character.json");
                CharacterFile character = File.Exists(characterPath) ? CharacterFile.Load(characterPath) : null;
                string text = Jobs.SummaryText(result, build, cover, character);
                Debug.Log(text);
                if (!Application.isBatchMode) SummaryWindow.Open(text, cover, outDir);
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                EditorUtility.DisplayDialog("ClappeReal", "ClappeReal: " + e.Message, "OK");
            }
            finally
            {
                running = false;
                EditorUtility.ClearProgressBar();
            }
            return build;
        }

        static bool OnPath(string exe)
        {
            try
            {
                using Process p = Process.Start(new ProcessStartInfo("where", exe)
                    { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true });
                p?.WaitForExit(5000);
                return p != null && p.ExitCode == 0;
            }
            catch (Exception)
            {
                return false;
            }
        }

        /// <summary>The batch file Set up stage 1 runs in a command window: the Python environment, then SAM 3D
        /// Body's code at the tested commit.</summary>
        public static string SetupScript(string folder)
        {
            string scene = Path.Combine(folder, "scene");
            return string.Join("\r\n",
                "@echo off",
                "chcp 65001 >nul",
                $"cd /d \"{scene}\" || goto :fail",
                "uv sync --locked || goto :fail",
                "if not exist \"vendor\\sam-3d-body\\sam_3d_body\" (",
                $"  git clone {SamRepo} vendor\\sam-3d-body || goto :fail",
                ")",
                $"git -C vendor\\sam-3d-body checkout -q {SamCommit} || goto :fail",
                "echo.",
                "echo Stage 1 is set up. You can close this window.",
                "goto :eof",
                ":fail",
                "echo.",
                "echo Set up stopped: see the message above.",
                "");
        }

        [MenuItem("Tools/ClappeReal/Set up stage 1...", false, 20)]
        public static void SetUpStage1()
        {
            string folder = Settings.Load(ProjectSettingsDir).Folder;
            string problem = Settings.CheckFolder(folder);
            if (problem != null && !problem.StartsWith("Stage 1 is not set up"))
            {
                EditorUtility.DisplayDialog("ClappeReal", problem, "OK");
                return;
            }
            foreach (string tool in new[] { "uv", "git" })
                if (!OnPath(tool))
                {
                    EditorUtility.DisplayDialog("ClappeReal", $"{tool} is not on PATH. Install it, restart Unity, then try again.", "OK");
                    return;
                }
            string dir = Path.Combine(ProjectRoot, "Library", "ClappeReal");
            Directory.CreateDirectory(dir);
            string script = Path.Combine(dir, "setup_stage1.cmd");
            File.WriteAllText(script, SetupScript(folder), new UTF8Encoding(false));
            Process.Start(new ProcessStartInfo("cmd.exe", $"/k \"\"{script}\"\"") { UseShellExecute = true });
            string hf = Path.Combine(folder, "scene", ".venv", "Scripts", "hf.exe");
            EditorUtility.DisplayDialog("ClappeReal",
                "Stage 1 is being set up in the command window (a few GB the first time).\n\n" +
                "The body-motion model, SAM 3D Body, needs Hugging Face access once:\n" +
                $"1. Request access at {AccessUrl} (signed in to Hugging Face).\n" +
                $"2. When it is granted, run in a terminal:\n   \"{hf}\" auth login\n\n" +
                "Then use Tools > ClappeReal > Whole scene from video.", "OK");
        }

        [MenuItem("Tools/ClappeReal/Settings...", false, 21)]
        public static void OpenSettings() => SettingsWindow.Open(ProjectSettingsDir);
    }

    public class SettingsWindow : EditorWindow
    {
        [SerializeField] string dir;
        [SerializeField] string folder;

        public static void Open(string projectSettingsDir)
        {
            var w = GetWindow<SettingsWindow>(true, "ClappeReal Settings", true);
            w.dir = projectSettingsDir;
            w.folder = Settings.Load(projectSettingsDir).Folder ?? "";
            w.minSize = new Vector2(520, 110);
            w.Show();
        }

        void OnGUI()
        {
            EditorGUILayout.LabelField("Your ClappeReal folder (your clone of the repo):");
            using (new EditorGUILayout.HorizontalScope())
            {
                folder = EditorGUILayout.TextField(folder);
                if (GUILayout.Button("Browse...", GUILayout.Width(80)))
                {
                    string picked = EditorUtility.OpenFolderPanel("ClappeReal folder", folder, "");
                    if (!string.IsNullOrEmpty(picked)) folder = picked;
                }
            }
            string problem = Settings.CheckFolder(folder);
            EditorGUILayout.HelpBox(problem ?? "Ready: stage 1 can run.", problem == null ? MessageType.Info : MessageType.Warning);
            if (GUILayout.Button("Save"))
            {
                new Settings { Folder = folder }.Save(dir);
                Close();
            }
        }
    }
}
