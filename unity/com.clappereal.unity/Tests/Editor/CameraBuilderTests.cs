using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor.Tests
{
    public class CameraBuilderTests
    {
        static SceneFile Scene()
        {
            SceneFile.CameraKey Key(int f, float x) => new SceneFile.CameraKey
            {
                frame = f, position = new[] { x, 0f, 1.5f }, forward = new[] { 0f, 1f, 0f }, up = new[] { 0f, 0f, 1f }, focal_mm = 30f,
            };
            return new SceneFile
            {
                clip = new SceneFile.Clip { shot = new[] { 10, 13 }, fps = 24f },
                camera = new SceneFile.CameraTrack { sensor_width_mm = 36f, sensor_height_mm = 24f, frames = new[] { Key(10, 0f), Key(13, 0.3f) } },
            };
        }

        static AnimationCurve Curve(AnimationClip clip, string p) =>
            AnimationUtility.GetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Transform), p));

        [Test]
        public void FloorOffsets_LowerTheCameraAtEveryMotionFrame()
        {
            var motion = new MotionFile
            {
                shot = new[] { 10, 13 }, fps = 24f,
                frames = Enumerable.Range(10, 4).Select(f => new MotionFile.Frame { frame = f, floor_offset = 0.1f }).ToArray(),
            };
            Camera cam = CameraBuilder.Build(Scene(), 24f, motion, out AnimationClip clip);
            try
            {
                Keyframe[] y = Curve(clip, "m_LocalPosition.y").keys;
                Assert.AreEqual(4, y.Length);
                Assert.AreEqual(1.4f, y[1].value, 1e-5f);
                Assert.AreEqual(0.1f, Curve(clip, "m_LocalPosition.x").keys[1].value, 1e-5f);  // a third of the way
            }
            finally
            {
                Object.DestroyImmediate(cam.gameObject);
            }
        }

        [Test]
        public void NoMotion_KeysTheCameraKeysOnly()
        {
            Camera cam = CameraBuilder.Build(Scene(), 24f, null, out AnimationClip clip);
            try
            {
                CollectionAssert.AreEqual(new[] { 0f, 3f / 24f }, Curve(clip, "m_LocalPosition.y").keys.Select(k => k.time).ToArray());
            }
            finally
            {
                Object.DestroyImmediate(cam.gameObject);
            }
        }
    }
}
