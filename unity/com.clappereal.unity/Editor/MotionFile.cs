using System;
using System.Collections.Generic;

namespace ClappeReal.Editor
{
    /// <summary>motion.json, version 1: per clip frame, the root position and a world-space delta from the
    /// T-pose for each of the 21 humanoid bones, quaternions [w, x, y, z] in scene axes.</summary>
    public class MotionFile
    {
        public static readonly string[] Bones =
        {
            "Hips", "Spine", "Chest", "Neck", "Head",
            "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
            "RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
            "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes",
            "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightToes",
        };

        public int version;
        public float fps;
        public int[] shot;
        public string units;
        public string axes;
        public string rest;
        public string rotation_space;
        public string[] bones;
        public Frame[] frames;
        public int[] missing_frames;
        public string[] warnings;
        /// <summary>Hips above the soles at rest, in metres (optional): the leg length the motion was grounded with.</summary>
        public float? hip_height_m;

        public class Frame
        {
            public int frame;
            public float[] root;
            public float[][] rotations;
            /// <summary>How far grounding lowered the body this frame (optional); engines lower the film camera with it.</summary>
            public float? floor_offset;
        }

        public static MotionFile Load(string path) => Json.Load<MotionFile>(path);

        public List<string> Validate()
        {
            var errors = new List<string>();
            if (version != 1) errors.Add($"version must be 1, got {version}");
            if (bones == null || bones.Length != Bones.Length || !((IList<string>)Bones).SequenceEqualTo(bones))
                errors.Add("bones must be the 21 humanoid bones in order");
            if (shot == null || shot.Length != 2) { errors.Add("shot must be [first, last]"); return errors; }
            foreach (Frame f in frames ?? Array.Empty<Frame>())
            {
                if (f.frame < shot[0] || f.frame > shot[1]) errors.Add($"frame {f.frame}: outside the shot {shot[0]}-{shot[1]}");
                if (f.root == null || f.root.Length != 3) errors.Add($"frame {f.frame}: root must be 3 numbers");
                int count = f.rotations?.Length ?? 0;
                if (count != Bones.Length) { errors.Add($"frame {f.frame}: {count} rotations, expected {Bones.Length}"); continue; }
                foreach (float[] q in f.rotations)
                {
                    if (q == null || q.Length != 4 || Math.Abs(Math.Sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]) - 1) > 1e-3)
                    {
                        errors.Add($"frame {f.frame}: rotations must be unit quaternions [w, x, y, z]");
                        break;
                    }
                }
            }
            return errors;
        }
    }

    static class ListExtensions
    {
        public static bool SequenceEqualTo(this IList<string> a, IList<string> b)
        {
            if (a.Count != b.Count) return false;
            for (int i = 0; i < a.Count; i++) if (a[i] != b[i]) return false;
            return true;
        }
    }
}
