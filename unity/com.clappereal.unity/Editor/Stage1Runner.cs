using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;

namespace ClappeReal.Editor
{
    /// <summary>Runs stage 1 (Python, GPU) beside the editor with a cancelable progress bar.</summary>
    public static class Stage1Runner
    {
        public const float TypicalSeconds = 300f;

        static ProcessStartInfo Start(string folder, string arguments)
        {
            var psi = new ProcessStartInfo(Settings.Python(folder), arguments)
            {
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
                WorkingDirectory = Path.Combine(folder, "scene"),
            };
            psi.EnvironmentVariables["PYTHONUTF8"] = "1";
            psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            psi.EnvironmentVariables["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1";
            return psi;
        }

        /// <summary>The whole process tree: stage 1 starts no children today, but a stray one must not keep the GPU.</summary>
        static void Kill(int pid)
        {
            try
            {
                using Process k = Process.Start(new ProcessStartInfo("taskkill", $"/T /F /PID {pid}") { UseShellExecute = false, CreateNoWindow = true });
                k?.WaitForExit(10000);
            }
            catch (Exception)
            {
                // already gone
            }
        }

        public static string Tail(string path, int lines)
        {
            try
            {
                return string.Join("\n", File.ReadAllLines(path, Encoding.UTF8).Reverse().Take(lines).Reverse());
            }
            catch (Exception)
            {
                return "";
            }
        }

        /// <summary>True when stage 1 finished with exit 0. On a failure it shows the log's last lines; on Cancel it
        /// stops Python and deletes outDir.</summary>
        public static bool Run(string folder, string video, string outDir)
        {
            Directory.CreateDirectory(outDir);
            string log = Path.Combine(outDir, "stage1.log");
            bool cancelled = false;
            int exit;
            string last = "starting";
            using (var writer = new StreamWriter(log, false, new UTF8Encoding(false)) { AutoFlush = true })
            using (var p = new Process { StartInfo = Start(folder, Jobs.Stage1Arguments(video, outDir)) })
            {
                void Line(object _, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    lock (writer)
                    {
                        writer.WriteLine(e.Data);
                        if (e.Data.Trim().Length > 0) last = e.Data.Trim();
                    }
                }
                p.OutputDataReceived += Line;
                p.ErrorDataReceived += Line;
                p.Start();
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();
                var clock = Stopwatch.StartNew();
                try
                {
                    while (!p.WaitForExit(500))
                    {
                        float s = (float)clock.Elapsed.TotalSeconds;
                        string shown;
                        lock (writer) shown = last.Length > 90 ? last.Substring(0, 90) + "…" : last;
                        if (EditorUtility.DisplayCancelableProgressBar("ClappeReal: stage 1",
                                $"{clock.Elapsed:mm\\:ss}  {shown}", Math.Min(0.95f, s / TypicalSeconds)))
                        {
                            cancelled = true;
                            Kill(p.Id);
                            p.WaitForExit(10000);
                            break;
                        }
                    }
                    if (!cancelled) p.WaitForExit();  // let the output handlers finish
                }
                finally
                {
                    EditorUtility.ClearProgressBar();
                }
                exit = cancelled ? -1 : p.ExitCode;
            }

            if (cancelled)
            {
                try { Directory.Delete(outDir, true); } catch (Exception) { /* a file still held: left for the user */ }
                return false;
            }
            if (exit != 0)
            {
                string result = Path.Combine(outDir, "result.json");
                string error = File.Exists(result) ? Stage1Result.Load(result).error : null;
                EditorUtility.DisplayDialog("ClappeReal", (error != null ? $"ClappeReal: {error}\n\n" : "") +
                    $"Stage 1 stopped (exit {exit}). Last lines of {log}:\n\n{Tail(log, 15)}", "OK");
                return false;
            }
            return true;
        }

        /// <summary>A short stage-1 command (the cover): waits up to a minute, false on failure.</summary>
        public static bool RunQuick(string folder, string arguments, out string output)
        {
            output = "";
            try
            {
                using var p = Process.Start(Start(folder, arguments));
                if (p == null) return false;
                var err = p.StandardError.ReadToEndAsync();
                string stdout = p.StandardOutput.ReadToEnd();
                if (!p.WaitForExit(60000)) { Kill(p.Id); return false; }
                output = stdout + err.Result;
                return p.ExitCode == 0;
            }
            catch (Exception e)
            {
                output = e.Message;
                return false;
            }
        }
    }
}
