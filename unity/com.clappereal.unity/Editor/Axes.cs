using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>
    /// Scene files use x right, y forward, z up (right-handed, metres). Unity uses x right, y up, z forward
    /// (left-handed). Swapping y and z is a mirror, so rotations keep their axis (mirrored) and flip their sign.
    /// </summary>
    public static class Axes
    {
        public static Vector3 Position(float[] xyz) => new Vector3(xyz[0], xyz[2], xyz[1]);

        /// <summary>Scene quaternion [w, x, y, z] to Unity.</summary>
        public static Quaternion Rotation(float[] wxyz) => new Quaternion(-wxyz[1], -wxyz[3], -wxyz[2], wxyz[0]);

        public static Quaternion LookRotation(float[] forward, float[] up) =>
            Quaternion.LookRotation(Position(forward), Position(up));
    }
}
