using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace ClappeReal.Editor
{
    /// <summary>What stage 1 did to an AV1 or long video: cut it to its longest shot as H.264.</summary>
    public class Stage1Prepared
    {
        public string source;
        public string note;
    }

    /// <summary>result.json of a stage-1 combined run.</summary>
    public class Stage1Result
    {
        public bool ok;
        public string error;
        public string video;
        public Stage1Prepared prepared;
        public string scene;
        public string character;
        public string motion;
        public string motion_error;
        public string[] warnings;
        public Dictionary<string, float> timings_s;
        public float? total_s;

        public static Stage1Result Load(string path) => Json.Load<Stage1Result>(path);
    }

    /// <summary>Command lines, run folders and the end-of-run summary: no editor state, so tests cover them.</summary>
    public static class Jobs
    {
        public static readonly string[] VideoExtensions = { "mp4", "mov", "mkv", "avi" };

        /// <summary>Stage 1's warning codes in words (combined, character and motion steps).</summary>
        public static readonly Dictionary<string, string> WarningText = new Dictionary<string, string>
        {
            ["performer"] = "the performer's position was not found; the character is placed in front of the camera",
            ["trust"] = "thigh, shin and spine could not all be measured; the parts not measured follow the motion's body",
            ["height"] = "the measured height is outside 1.40-2.10 m; it was not used",
            ["symmetry"] = "a left/right pair differs by more than 10%; the steadier side was used",
            ["people"] = "more than one person is in the clip; the largest was measured",
            ["motion_failed"] = "the body motion could not be made; the scene is built without it",
            ["missing"] = "the performer was not found in some frames; the character holds its last pose there",
            ["half_rate"] = "analysed every 2nd frame to stay within time",
            ["access"] = "SAM 3D Body needs Hugging Face access",
        };

        /// <summary>One argument for ProcessStartInfo.Arguments, parsed back whole by CommandLineToArgvW rules.</summary>
        public static string Quote(string arg)
        {
            var sb = new StringBuilder("\"");
            int slashes = 0;
            foreach (char c in arg)
            {
                if (c == '\\') { slashes++; continue; }
                if (c == '"') sb.Append('\\', slashes * 2 + 1);
                else sb.Append('\\', slashes);
                slashes = 0;
                sb.Append(c);
            }
            sb.Append('\\', slashes * 2);
            return sb.Append('"').ToString();
        }

        public static string Arguments(params string[] args) => string.Join(" ", args.Select(Quote));

        public static string Stage1Arguments(string video, string outDir) =>
            Arguments("-m", "clappereal_scene.combined", video, outDir, "--motion");

        public static string CoverArguments(string video, int frame, string png, string jpg) =>
            Arguments("-m", "clappereal_scene.cover", video, frame.ToString(CultureInfo.InvariantCulture), png, jpg);

        /// <summary>The file name without extension, every run of other characters turned into one "_" (the scripts'
        /// rule); "video" when nothing is left.</summary>
        public static string Stem(string video)
        {
            string stem = Regex.Replace(Path.GetFileNameWithoutExtension(video ?? ""), "[^A-Za-z0-9]+", "_").Trim('_');
            return stem.Length == 0 ? "video" : stem;
        }

        public static string OutDir(string projectRoot, string video, DateTime t) =>
            Path.Combine(projectRoot, "Library", "ClappeReal", $"{Stem(video)}_{t:yyyyMMdd_HHmmss}");

        static string Num(float v) => v.ToString("0.###", CultureInfo.InvariantCulture);

        /// <summary>The clip stage 1 worked on (a converted copy in the run folder, or the picked video): the cover reads its frames.</summary>
        public static string ClipFor(Stage1Result result, string video) =>
            string.IsNullOrEmpty(result?.video) ? video : result.video;

        public static string SummaryText(Stage1Result result, BuildResult build, string coverPath, CharacterFile character)
        {
            if (result == null || !result.ok) return $"ClappeReal: {result?.error ?? "the run failed"}";
            var lines = new List<string>();
            if (!string.IsNullOrEmpty(result.prepared?.note)) lines.Add("Note: " + result.prepared.note);
            foreach (string w in (result.warnings ?? Array.Empty<string>()).Concat(build?.Warnings ?? new List<string>()).Distinct())
                lines.Add("Warning: " + (WarningText.TryGetValue(w, out string text) ? text : w));
            if (!string.IsNullOrEmpty(result.motion_error)) lines.Add("Motion error: " + result.motion_error);
            if (character != null && character.height_m > 0f)
                lines.Add($"Measured height: {character.height_m.ToString("0.00", CultureInfo.InvariantCulture)} m" +
                          (character.sized ? "" : " (not used for sizing)"));
            if (!string.IsNullOrEmpty(coverPath)) lines.Add("Cover: " + coverPath);
            string steps = string.Join(", ", (result.timings_s ?? new Dictionary<string, float>()).Select(kv => $"{kv.Key} {Num(kv.Value)} s"));
            lines.Add($"Done in {Num(result.total_s ?? 0f)} s ({steps}).");
            if (build?.ScenePath != null) lines.Add("Scene: " + build.ScenePath);
            return string.Join("\n", lines);
        }
    }
}
