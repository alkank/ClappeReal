using System.Collections.Generic;

namespace ClappeReal.Editor
{
    /// <summary>character/character.json: the performer's height and the body segments stage 1 could measure.</summary>
    public class CharacterFile
    {
        public int version;
        public float height_m;
        public bool sized;
        public string[] warnings;
        public Dictionary<string, Segment> segments = new Dictionary<string, Segment>();

        public class Segment
        {
            public float? length_m;
            public int frames;
            public float? spread;
            public bool used;
            public string reason;
            public float? asymmetry;
        }

        public static CharacterFile Load(string path) => Json.Load<CharacterFile>(path);
    }
}
