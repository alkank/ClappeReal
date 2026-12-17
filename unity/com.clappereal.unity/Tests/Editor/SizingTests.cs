using System.Collections.Generic;
using NUnit.Framework;

namespace ClappeReal.Editor.Tests
{
    public class SizingTests
    {
        static CharacterFile Character() => new CharacterFile
        {
            height_m = 1.8f,
            segments = new Dictionary<string, CharacterFile.Segment>
            {
                ["thigh"] = new CharacterFile.Segment { length_m = 0.45f, used = true },
                ["shin"] = new CharacterFile.Segment { length_m = null, used = false },
            },
        };

        [Test]
        public void UnusedSegment_ScaleIsOne()
        {
            Assert.AreEqual(1f, Sizing.BoneScale(Character(), "shin", 0.4256f));
            Assert.AreEqual(1f, Sizing.BoneScale(Character(), "forearm", 0.2235f));
        }

        [Test]
        public void UsedSegment_RatioOfLengths() =>
            Assert.AreEqual(0.45f / 0.3905f, Sizing.BoneScale(Character(), "thigh", 0.3905f), 1e-5f);
    }
}
