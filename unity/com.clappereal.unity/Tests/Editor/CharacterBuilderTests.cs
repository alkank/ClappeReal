using System.Collections.Generic;
using NUnit.Framework;

namespace ClappeReal.Editor.Tests
{
    public class CharacterBuilderTests
    {
        static CharacterFile.Segment Seg(float? length) => new CharacterFile.Segment { length_m = length, used = length != null };

        [Test]
        public void Lengths_UnmeasuredSegmentsFollowTheMotionsBody()
        {
            var c = new CharacterFile { segments = new Dictionary<string, CharacterFile.Segment> { ["upper_arm"] = Seg(0.30f), ["forearm"] = Seg(null) } };
            Dictionary<string, float> l = CharacterBuilder.Lengths(c, 1.06f);
            float k = (1.06f - CharacterBuilder.FootHeight) / (0.3905f + 0.4256f);
            Assert.AreEqual(0.30f, l["upper_arm"], 1e-5f);
            Assert.AreEqual(0.2235f * k, l["forearm"], 1e-5f);
            Assert.AreEqual(0.1787f * k, l["neck_head"], 1e-5f);
            Assert.AreEqual(1.06f, CharacterBuilder.FootHeight + l["thigh"] + l["shin"], 1e-5f);
        }

        [Test]
        public void Lengths_NoMotion_KeepsMannequinForUnmeasured()
        {
            Dictionary<string, float> l = CharacterBuilder.Lengths(null, null);
            Assert.AreEqual(0.2235f, l["forearm"], 1e-6f);
        }
    }
}
