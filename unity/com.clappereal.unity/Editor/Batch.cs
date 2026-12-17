using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>Unity.exe -batchmode -projectPath &lt;project&gt; -executeMethod ClappeReal.Editor.Batch.BuildFromCommandLine
    /// -clappeOut &lt;stage-1 out dir&gt; [-clappeName &lt;clip name&gt;]: builds the scene without the menu.</summary>
    public static class Batch
    {
        static string Arg(string[] args, string name)
        {
            int i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }

        public static void BuildFromCommandLine()
        {
            string[] args = Environment.GetCommandLineArgs();
            string outDir = Arg(args, "-clappeOut");
            int code = 0;
            try
            {
                if (string.IsNullOrEmpty(outDir)) throw new ArgumentException("Pass -clappeOut <stage-1 out dir>");
                string name = Arg(args, "-clappeName") ?? Path.GetFileName(Path.GetFullPath(outDir).TrimEnd('\\', '/'));
                BuildResult r = SceneBuilder.Build(outDir, name);
                Debug.Log($"ClappeReal: built {r.ScenePath}");
                foreach (string w in r.Warnings) Debug.LogWarning("ClappeReal: " + w);
            }
            catch (Exception e)
            {
                Debug.LogError("ClappeReal: " + e);
                code = 1;
            }
            if (Application.isBatchMode) EditorApplication.Exit(code);
        }
    }
}
