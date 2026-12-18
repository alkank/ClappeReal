using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using NUnit.Framework;

namespace ClappeReal.Editor.Tests
{
    public class JobsTests
    {
        [DllImport("shell32.dll", SetLastError = true)]
        static extern IntPtr CommandLineToArgvW([MarshalAs(UnmanagedType.LPWStr)] string cmdLine, out int numArgs);

        [DllImport("kernel32.dll")]
        static extern IntPtr LocalFree(IntPtr mem);

        static string[] Parse(string arguments)
        {
            IntPtr argv = CommandLineToArgvW("python.exe " + arguments, out int n);
            try
            {
                var args = new string[n - 1];
                for (int i = 1; i < n; i++) args[i - 1] = Marshal.PtrToStringUni(Marshal.ReadIntPtr(argv, i * IntPtr.Size));
                return args;
            }
            finally
            {
                LocalFree(argv);
            }
        }

        [Test]
        public void Stage1Arguments_KeepsPathWhole()
        {
            const string video = @"C:\My Clips\take[1] ç.mp4";
            const string outDir = @"C:\Unity Projects\ş\Library\ClappeReal\take_1_20261218_101500\";
            string[] args = Parse(Jobs.Stage1Arguments(video, outDir));
            CollectionAssert.AreEqual(new[] { "-m", "clappereal_scene.combined", video, outDir, "--motion" }, args);
        }

        [Test]
        public void OutDir_StemRule()
        {
            string dir = Jobs.OutDir(@"C:\Proj", @"D:\clips\My Clip (final).mp4", new DateTime(2026, 12, 18, 10, 15, 0));
            Assert.AreEqual(Path.Combine(@"C:\Proj", "Library", "ClappeReal", "My_Clip_final_20261218_101500"), dir);
            StringAssert.StartsWith("video_", Path.GetFileName(Jobs.OutDir(@"C:\Proj", @"D:\ççç.mp4", DateTime.Now)));
        }

        [Test]
        public void SummaryText_Lists()
        {
            var result = new Stage1Result
            {
                ok = true, warnings = new[] { "missing", "something_new" }, total_s = 270.5f,
                timings_s = new Dictionary<string, float> { ["reconstruct"] = 60f, ["motion_pose"] = 52f },
            };
            var build = new BuildResult { ScenePath = "Assets/ClappeReal/seraph_1/seraph.unity" };
            build.Warnings.Add(Materials.HdrpWarning);
            var character = new CharacterFile { height_m = 1.75f, sized = true };
            string text = Jobs.SummaryText(result, build, @"C:\out\cover.jpg", character);
            StringAssert.Contains("Warning: the performer was not found in some frames", text);
            StringAssert.Contains("Warning: something_new", text);
            StringAssert.Contains("Warning: " + Materials.HdrpWarning, text);
            StringAssert.Contains("Measured height: 1.75 m", text);
            StringAssert.Contains(@"Cover: C:\out\cover.jpg", text);
            StringAssert.Contains("Done in 270.5 s (reconstruct 60 s, motion_pose 52 s).", text);
            StringAssert.Contains("Scene: Assets/ClappeReal/seraph_1/seraph.unity", text);
        }

        [Test]
        public void SummaryText_MotionFailed_NamesTheError()
        {
            var result = new Stage1Result { ok = true, warnings = new[] { "motion_failed" }, motion_error = "CUDA out of memory" };
            string text = Jobs.SummaryText(result, new BuildResult { ScenePath = "Assets/a.unity" }, null, null);
            StringAssert.Contains("Warning: the body motion could not be made; the scene is built without it", text);
            StringAssert.Contains("Motion error: CUDA out of memory", text);
        }

        [Test]
        public void SummaryText_NotesAConvertedVideoFirst()
        {
            var result = new Stage1Result { ok = true, warnings = new[] { "missing" },
                                            prepared = new Stage1Prepared { note = "the clip was cut" } };
            string text = Jobs.SummaryText(result, null, null, null);
            StringAssert.StartsWith("Note: the clip was cut\nWarning: ", text);
        }

        [Test]
        public void ClipFor_IsTheClipStage1Used()
        {
            Assert.AreEqual(@"C:\out\seraph.mp4", Jobs.ClipFor(new Stage1Result { video = @"C:\out\seraph.mp4" }, @"D:\v\seraph.mp4"));
            Assert.AreEqual(@"D:\v\seraph.mp4", Jobs.ClipFor(new Stage1Result(), @"D:\v\seraph.mp4"));
        }

        /// <summary>Pressing Play reloads the editor's scripts: unserialized window fields would come back empty.</summary>
        [TestCase(typeof(SummaryWindow), "text", "cover", "outDir")]
        [TestCase(typeof(SettingsWindow), "dir", "folder")]
        public void Windows_KeepTheirFieldsOverADomainReload(System.Type window, params string[] fields)
        {
            foreach (string name in fields)
            {
                var f = window.GetField(name, System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
                Assert.IsNotNull(f, name);
                Assert.IsTrue(f.IsDefined(typeof(UnityEngine.SerializeField), false), name);
            }
        }

        [Test]
        public void SummaryText_Failure()
        {
            var result = new Stage1Result { ok = false, error = "No person found in the shot" };
            Assert.AreEqual("ClappeReal: No person found in the shot", Jobs.SummaryText(result, null, null, null));
        }
    }
}
