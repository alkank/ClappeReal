using System.IO;
using System.Runtime.CompilerServices;
using NUnit.Framework;

namespace ClappeReal.Editor.Tests
{
    public class MotionFileTests
    {
        static string Here([CallerFilePath] string file = "") => Path.GetDirectoryName(file);
        static string Sample => Path.Combine(Here(), "Data", "motion_sample.json");

        [Test]
        public void Load_Sample_HasBonesAndFrames()
        {
            MotionFile m = MotionFile.Load(Sample);
            Assert.AreEqual(21, m.bones.Length);
            Assert.AreEqual("Hips", m.bones[0]);
            Assert.AreEqual(2, m.frames.Length);
            Assert.AreEqual(4, m.frames[1].frame);
            Assert.AreEqual(0.1f, m.frames[1].root[0], 1e-6f);
            Assert.AreEqual(4, m.frames[0].rotations[0].Length);
            CollectionAssert.IsEmpty(m.Validate());
        }

        [Test]
        public void Validate_WrongRotationCount_NamesFrame()
        {
            MotionFile m = MotionFile.Load(Sample);
            m.frames[1].rotations = new float[3][];
            StringAssert.Contains("frame 4", string.Join(" | ", m.Validate()));
        }
    }
}
