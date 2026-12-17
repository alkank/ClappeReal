namespace ClappeReal.Editor
{
    public static class Sizing
    {
        /// <summary>How much to stretch one mannequin bone so the segment matches the performer; 1 when stage 1
        /// did not trust its measurement.</summary>
        public static float BoneScale(CharacterFile character, string segment, float mannequinLength)
        {
            if (character?.segments == null || mannequinLength <= 0f) return 1f;
            if (!character.segments.TryGetValue(segment, out CharacterFile.Segment s)) return 1f;
            if (!s.used || s.length_m == null || s.length_m <= 0f) return 1f;
            return s.length_m.Value / mannequinLength;
        }
    }
}
