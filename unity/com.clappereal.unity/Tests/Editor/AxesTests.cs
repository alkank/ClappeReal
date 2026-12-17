using NUnit.Framework;
using UnityEngine;

namespace ClappeReal.Editor.Tests
{
    public class AxesTests
    {
        static void Near(Vector3 expected, Vector3 actual) =>
            Assert.Less(Vector3.Distance(expected, actual), 1e-4f, $"expected {expected}, got {actual}");

        [Test]
        public void Position_SwapsYAndZ() => Near(new Vector3(1, 3, 2), Axes.Position(new[] { 1f, 2f, 3f }));

        [Test]
        public void Rotation_90AboutSceneZ_Is90AboutUnityY()
        {
            // scene: +x turning toward +y (forward); Unity: +x turning toward +z (forward)
            float s = Mathf.Sqrt(0.5f);
            Quaternion q = Axes.Rotation(new[] { s, 0f, 0f, s });
            Near(Vector3.forward, q * Vector3.right);
            Near(Vector3.up, q * Vector3.up);
        }

        [Test]
        public void LookRotation_SceneForwardY_IsUnityForwardZ()
        {
            Quaternion q = Axes.LookRotation(new[] { 0f, 1f, 0f }, new[] { 0f, 0f, 1f });
            Near(Vector3.forward, q * Vector3.forward);
            Near(Vector3.up, q * Vector3.up);
        }
    }
}
