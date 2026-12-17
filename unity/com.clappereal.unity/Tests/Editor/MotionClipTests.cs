using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor.Tests
{
    public class MotionClipTests
    {
        Animator animator;

        [SetUp]
        public void SetUp()
        {
            var scene = new SceneFile { clip = new SceneFile.Clip { shot = new[] { 10, 13 }, fps = 24f } };
            animator = CharacterBuilder.Build(null, scene, 0.9f, null, new List<string>(), false);
        }

        [TearDown]
        public void TearDown() => Object.DestroyImmediate(animator.gameObject);

        static MotionFile Motion(params int[] frames)
        {
            float[][] identity = Enumerable.Range(0, 21).Select(_ => new[] { 1f, 0f, 0f, 0f }).ToArray();
            return new MotionFile
            {
                version = 1, fps = 24f, shot = new[] { 10, 13 }, bones = MotionFile.Bones,
                frames = frames.Select(f => new MotionFile.Frame { frame = f, root = new[] { 0f, 2f, 0.9f }, rotations = identity })
                    .ToArray(),
            };
        }

        static AnimationCurve Curve(AnimationClip clip, string name) =>
            AnimationUtility.GetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Animator), name));

        [Test]
        public void IdentityDeltas_GiveTPoseMuscles()
        {
            var handler = new HumanPoseHandler(animator.avatar, animator.transform);
            var rest = new HumanPose();
            handler.GetHumanPose(ref rest);

            AnimationClip clip = MotionClip.Build(Motion(10, 11), animator);
            int checkedMuscles = 0;
            for (int i = 0; i < HumanTrait.MuscleCount; i++)
            {
                AnimationCurve c = Curve(clip, HumanTrait.MuscleName[i]);
                if (c == null) continue;
                Assert.AreEqual(rest.muscles[i], c.keys[0].value, 0.01f, HumanTrait.MuscleName[i]);
                checkedMuscles++;
            }
            Assert.Greater(checkedMuscles, 40);
        }

        [Test]
        public void MissingFrames_NotKeyed()
        {
            AnimationClip clip = MotionClip.Build(Motion(10, 11, 13), animator);
            CollectionAssert.AreEqual(new[] { 0f, 1f / 24f, 3f / 24f }, Curve(clip, "RootT.x").keys.Select(k => k.time).ToArray());
        }
    }
}
