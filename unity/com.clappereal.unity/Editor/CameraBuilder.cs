using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>Film_Camera: the film camera's path as an AnimationClip. Keyed at each analysed frame; with a motion
    /// that carries floor offsets, keyed at every motion frame and lowered by the offset, so the character keeps the
    /// framing it had in the film while its feet stay on the floor.</summary>
    public static class CameraBuilder
    {
        public const string Name = "Film_Camera";

        /// <summary>Vertical field of view in degrees for a lens on a sensor of the given height.</summary>
        public static float FieldOfView(float focalMm, float sensorHeightMm) =>
            2f * Mathf.Atan(sensorHeightMm / (2f * focalMm)) * Mathf.Rad2Deg;

        /// <summary>The camera at a clip frame: position and focal length lerped, rotation slerped between the
        /// neighbouring keys, held outside them.</summary>
        public static (Vector3 position, Quaternion rotation, float focalMm) At(SceneFile.CameraKey[] keys, float frame)
        {
            SceneFile.CameraKey[] k = keys.OrderBy(x => x.frame).ToArray();
            int i = 0;
            while (i < k.Length - 2 && frame > k[i + 1].frame) i++;
            SceneFile.CameraKey a = k[i], b = k[System.Math.Min(i + 1, k.Length - 1)];
            float t = b.frame == a.frame ? 0f : Mathf.Clamp01((frame - a.frame) / (b.frame - a.frame));
            return (Vector3.Lerp(Axes.Position(a.position), Axes.Position(b.position), t),
                Quaternion.Slerp(Axes.LookRotation(a.forward, a.up), Axes.LookRotation(b.forward, b.up), t),
                Mathf.Lerp(a.focal_mm, b.focal_mm, t));
        }

        public static Camera Build(SceneFile s, float fps, MotionFile motion, out AnimationClip clip)
        {
            var go = new GameObject(Name);
            Camera cam = go.AddComponent<Camera>();
            cam.nearClipPlane = 0.05f;
            SceneFile.CameraKey[] keys = s.camera.frames;
            float sensorH = s.camera.sensor_height_mm;
            int start = s.clip.shot[0];

            var samples = new List<(int frame, float drop)>();
            if (motion?.frames != null && motion.frames.Any(f => f.floor_offset != null))
                samples.AddRange(motion.frames.OrderBy(f => f.frame).Select(f => (f.frame, f.floor_offset ?? 0f)));
            else samples.AddRange(keys.OrderBy(k => k.frame).Select(k => (k.frame, 0f)));

            var curves = new AnimationCurve[8];
            for (int i = 0; i < curves.Length; i++) curves[i] = new AnimationCurve();
            Quaternion previous = Quaternion.identity;
            for (int n = 0; n < samples.Count; n++)
            {
                (int frame, float drop) = samples[n];
                (Vector3 p, Quaternion q, float focal) = At(keys, frame);
                p.y -= drop;
                if (n > 0 && Quaternion.Dot(q, previous) < 0f) q = new Quaternion(-q.x, -q.y, -q.z, -q.w);
                previous = q;
                float[] values = { p.x, p.y, p.z, q.x, q.y, q.z, q.w, FieldOfView(focal, sensorH) };
                float t = (frame - start) / fps;
                for (int i = 0; i < values.Length; i++) curves[i].AddKey(t, values[i]);
                if (n == 0)
                {
                    go.transform.SetPositionAndRotation(p, q);
                    cam.fieldOfView = values[7];
                }
            }

            clip = new AnimationClip { name = Name, frameRate = fps };
            string[] props = { "m_LocalPosition.x", "m_LocalPosition.y", "m_LocalPosition.z",
                "m_LocalRotation.x", "m_LocalRotation.y", "m_LocalRotation.z", "m_LocalRotation.w" };
            for (int i = 0; i < props.Length; i++)
                AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Transform), props[i]), curves[i]);
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Camera), "field of view"), curves[7]);
            return cam;
        }
    }
}
