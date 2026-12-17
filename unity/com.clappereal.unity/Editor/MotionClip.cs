using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>
    /// motion.json to a Humanoid AnimationClip: each frame poses the T-posed mannequin (bone world rotation = delta *
    /// rest, hips at the root position), reads the pose back as muscles with HumanPoseHandler and keys them. Any
    /// humanoid can play the clip. Missing frames are not keyed, so the curves hold the last pose.
    /// </summary>
    public static class MotionClip
    {
        public static AnimationClip Build(MotionFile m, Animator animator)
        {
            Transform root = animator.transform;
            HumanBodyBones[] ids = MotionFile.Bones.Select(n => (HumanBodyBones)Enum.Parse(typeof(HumanBodyBones), n)).ToArray();
            Transform[] bones = ids.Select(animator.GetBoneTransform).ToArray();
            int[] order = Enumerable.Range(0, bones.Length).OrderBy(i => Depth(bones[i], root)).ToArray();

            Transform[] all = root.GetComponentsInChildren<Transform>();
            Vector3[] restPos = all.Select(t => t.localPosition).ToArray();
            Quaternion[] restRot = all.Select(t => t.localRotation).ToArray();
            Quaternion[] restWorld = bones.Select(b => Quaternion.Inverse(root.rotation) * b.rotation).ToArray();

            int[] muscles = Enumerable.Range(0, HumanTrait.MuscleCount)
                .Where(i => HumanTrait.BoneFromMuscle(i) < (int)HumanBodyBones.LeftThumbProximal).ToArray();
            string[] rootNames = { "RootT.x", "RootT.y", "RootT.z", "RootQ.x", "RootQ.y", "RootQ.z", "RootQ.w" };
            var rootCurves = rootNames.Select(_ => new AnimationCurve()).ToArray();
            var muscleCurves = muscles.Select(_ => new AnimationCurve()).ToArray();

            var handler = new HumanPoseHandler(animator.avatar, root);
            var pose = new HumanPose();
            Quaternion previous = Quaternion.identity;
            try
            {
                foreach (MotionFile.Frame f in m.frames.OrderBy(f => f.frame))
                {
                    float t = (f.frame - m.shot[0]) / m.fps;
                    bones[0].position = root.TransformPoint(Axes.Position(f.root));
                    foreach (int i in order)
                        bones[i].rotation = root.rotation * Axes.Rotation(f.rotations[i]) * restWorld[i];
                    handler.GetHumanPose(ref pose);

                    Quaternion q = pose.bodyRotation;
                    if (rootCurves[3].length > 0 && Quaternion.Dot(q, previous) < 0f) q = new Quaternion(-q.x, -q.y, -q.z, -q.w);
                    previous = q;
                    float[] values = { pose.bodyPosition.x, pose.bodyPosition.y, pose.bodyPosition.z, q.x, q.y, q.z, q.w };
                    for (int i = 0; i < values.Length; i++) rootCurves[i].AddKey(t, values[i]);
                    for (int i = 0; i < muscles.Length; i++) muscleCurves[i].AddKey(t, pose.muscles[muscles[i]]);
                }
            }
            finally
            {
                handler.Dispose();
                for (int i = 0; i < all.Length; i++) all[i].SetLocalPositionAndRotation(restPos[i], restRot[i]);
            }

            var clip = new AnimationClip { name = "Motion", frameRate = m.fps };
            for (int i = 0; i < rootNames.Length; i++) Set(clip, rootNames[i], rootCurves[i]);
            for (int i = 0; i < muscles.Length; i++) Set(clip, HumanTrait.MuscleName[muscles[i]], muscleCurves[i]);
            return clip;
        }

        static void Set(AnimationClip clip, string property, AnimationCurve curve) =>
            AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Animator), property), curve);

        static int Depth(Transform t, Transform root)
        {
            int d = 0;
            for (; t != null && t != root; t = t.parent) d++;
            return d;
        }
    }
}
