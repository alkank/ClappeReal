using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>
    /// The gray mannequin: a T-posed humanoid built in code (every bone with no rotation, facing Unity +z, left arm
    /// along -x, soles at y = 0), gray capsules on the bones, and a human Avatar. Segments come from character.json.
    /// </summary>
    public static class CharacterBuilder
    {
        public const string Name = "Character";
        public const float FootHeight = 0.08f;
        public const float ToeLength = 0.12f;
        public const string NoPerformerWarning =
            "scene.json has no performer position: the character stands 3 m in front of the camera";

        /// <summary>The mannequin's own lengths in metres: the same table as stage 1's MANNEQUIN_M.</summary>
        public static readonly Dictionary<string, float> Mannequin = new Dictionary<string, float>
        {
            ["thigh"] = 0.3905f, ["shin"] = 0.4256f, ["upper_arm"] = 0.2665f, ["forearm"] = 0.2235f,
            ["spine"] = 0.4408f, ["neck_head"] = 0.1787f, ["shoulder_width"] = 0.3556f, ["hip_width"] = 0.1550f,
        };

        static bool Measured(CharacterFile c, string segment) =>
            c?.segments != null && c.segments.TryGetValue(segment, out CharacterFile.Segment s) && s.used &&
            s.length_m != null && s.length_m > 0f;

        /// <summary>Segment lengths. Measured ones come from character.json. With a motion, the others follow the body
        /// the motion was made with: scaled by <paramref name="hipHeight"/> over the mannequin's hip height, and with
        /// only one of thigh and shin measured, the other fills the leg, so the feet meet the floor where the motion
        /// put them. Without a motion they keep the mannequin's length.</summary>
        public static Dictionary<string, float> Lengths(CharacterFile c, float? hipHeight)
        {
            var l = Mannequin.ToDictionary(kv => kv.Key, kv => kv.Value * Sizing.BoneScale(c, kv.Key, kv.Value));
            if (!(hipHeight is float h) || h <= FootHeight + 0.2f) return l;
            float legs = h - FootHeight;
            float k = legs / (Mannequin["thigh"] + Mannequin["shin"]);
            foreach (string segment in Mannequin.Keys)
                if (!Measured(c, segment)) l[segment] = Mannequin[segment] * k;
            bool thigh = Measured(c, "thigh"), shin = Measured(c, "shin");
            if (thigh != shin)
            {
                string free = thigh ? "shin" : "thigh", fixedOne = thigh ? "thigh" : "shin";
                if (legs - l[fixedOne] > 0.1f) l[free] = legs - l[fixedOne];
            }
            return l;
        }

        public static Animator Build(CharacterFile c, SceneFile s, float? hipHeight, Material material,
            List<string> warnings, bool placeAtPerformer)
        {
            Dictionary<string, float> l = Lengths(c, hipHeight);
            float hipY = FootHeight + l["shin"] + l["thigh"];
            float spine = l["spine"], shoulderY = hipY + 0.92f * spine, halfW = l["shoulder_width"] / 2f;
            float halfHip = l["hip_width"] / 2f;

            var root = new GameObject(Name);
            var bones = new Dictionary<HumanBodyBones, Transform>();

            Transform Bone(HumanBodyBones b, HumanBodyBones? parent, Vector3 position)
            {
                var t = new GameObject(b.ToString()).transform;
                t.SetParent(parent == null ? root.transform : bones[parent.Value], false);
                t.position = position;
                bones[b] = t;
                return t;
            }

            Bone(HumanBodyBones.Hips, null, new Vector3(0f, hipY, 0f));
            Bone(HumanBodyBones.Spine, HumanBodyBones.Hips, new Vector3(0f, hipY + 0.2f * spine, 0f));
            Bone(HumanBodyBones.Chest, HumanBodyBones.Spine, new Vector3(0f, hipY + 0.55f * spine, 0f));
            Bone(HumanBodyBones.Neck, HumanBodyBones.Chest, new Vector3(0f, hipY + spine, 0f));
            Bone(HumanBodyBones.Head, HumanBodyBones.Neck, new Vector3(0f, hipY + spine + 0.4f * l["neck_head"], 0f));
            foreach (float side in new[] { -1f, 1f })
            {
                bool left = side < 0f;
                HumanBodyBones Pick(HumanBodyBones a, HumanBodyBones b) => left ? a : b;
                var shoulder = Pick(HumanBodyBones.LeftShoulder, HumanBodyBones.RightShoulder);
                var upperArm = Pick(HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm);
                var lowerArm = Pick(HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm);
                var hand = Pick(HumanBodyBones.LeftHand, HumanBodyBones.RightHand);
                Bone(shoulder, HumanBodyBones.Chest, new Vector3(side * 0.03f, shoulderY, 0f));
                Bone(upperArm, shoulder, new Vector3(side * halfW, shoulderY, 0f));
                Bone(lowerArm, upperArm, new Vector3(side * (halfW + l["upper_arm"]), shoulderY, 0f));
                Bone(hand, lowerArm, new Vector3(side * (halfW + l["upper_arm"] + l["forearm"]), shoulderY, 0f));

                var upperLeg = Pick(HumanBodyBones.LeftUpperLeg, HumanBodyBones.RightUpperLeg);
                var lowerLeg = Pick(HumanBodyBones.LeftLowerLeg, HumanBodyBones.RightLowerLeg);
                var foot = Pick(HumanBodyBones.LeftFoot, HumanBodyBones.RightFoot);
                var toes = Pick(HumanBodyBones.LeftToes, HumanBodyBones.RightToes);
                Bone(upperLeg, HumanBodyBones.Hips, new Vector3(side * halfHip, hipY, 0f));
                Bone(lowerLeg, upperLeg, new Vector3(side * halfHip, FootHeight + l["shin"], 0f));
                Bone(foot, lowerLeg, new Vector3(side * halfHip, FootHeight, 0f));
                Bone(toes, foot, new Vector3(side * halfHip, 0.02f, ToeLength));
            }

            void Capsule(HumanBodyBones on, Vector3 a, Vector3 b, float radius)
            {
                GameObject g = GameObject.CreatePrimitive(PrimitiveType.Capsule);
                Object.DestroyImmediate(g.GetComponent<Collider>());
                g.name = on + "_mesh";
                g.transform.SetParent(bones[on], false);
                g.transform.position = (a + b) / 2f;
                g.transform.rotation = Quaternion.FromToRotation(Vector3.up, b - a);
                g.transform.localScale = new Vector3(2f * radius, Mathf.Max((b - a).magnitude, 2f * radius) / 2f, 2f * radius);
                if (material != null) g.GetComponent<Renderer>().sharedMaterial = material;
            }

            Vector3 P(HumanBodyBones b) => bones[b].position;
            Capsule(HumanBodyBones.Hips, P(HumanBodyBones.LeftUpperLeg), P(HumanBodyBones.RightUpperLeg), 0.11f);
            Capsule(HumanBodyBones.Spine, P(HumanBodyBones.Spine), P(HumanBodyBones.Chest), 0.12f);
            Capsule(HumanBodyBones.Chest, P(HumanBodyBones.Chest), P(HumanBodyBones.Neck), 0.14f);
            Capsule(HumanBodyBones.Neck, P(HumanBodyBones.Neck), P(HumanBodyBones.Head), 0.05f);
            Vector3 head = P(HumanBodyBones.Head);
            Capsule(HumanBodyBones.Head, head, head + new Vector3(0f, 0.6f * l["neck_head"] + 0.1f, 0f), 0.1f);
            foreach (bool left in new[] { true, false })
            {
                HumanBodyBones B(HumanBodyBones a, HumanBodyBones r) => left ? a : r;
                float side = left ? -1f : 1f;
                Capsule(B(HumanBodyBones.LeftShoulder, HumanBodyBones.RightShoulder),
                    P(B(HumanBodyBones.LeftShoulder, HumanBodyBones.RightShoulder)), P(B(HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm)), 0.05f);
                Capsule(B(HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm),
                    P(B(HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm)), P(B(HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm)), 0.05f);
                Capsule(B(HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm),
                    P(B(HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm)), P(B(HumanBodyBones.LeftHand, HumanBodyBones.RightHand)), 0.04f);
                Vector3 hand = P(B(HumanBodyBones.LeftHand, HumanBodyBones.RightHand));
                Capsule(B(HumanBodyBones.LeftHand, HumanBodyBones.RightHand), hand, hand + new Vector3(side * 0.18f, 0f, 0f), 0.04f);
                Capsule(B(HumanBodyBones.LeftUpperLeg, HumanBodyBones.RightUpperLeg),
                    P(B(HumanBodyBones.LeftUpperLeg, HumanBodyBones.RightUpperLeg)), P(B(HumanBodyBones.LeftLowerLeg, HumanBodyBones.RightLowerLeg)), 0.07f);
                Capsule(B(HumanBodyBones.LeftLowerLeg, HumanBodyBones.RightLowerLeg),
                    P(B(HumanBodyBones.LeftLowerLeg, HumanBodyBones.RightLowerLeg)), P(B(HumanBodyBones.LeftFoot, HumanBodyBones.RightFoot)), 0.055f);
                Vector3 foot = P(B(HumanBodyBones.LeftFoot, HumanBodyBones.RightFoot));
                Capsule(B(HumanBodyBones.LeftFoot, HumanBodyBones.RightFoot),
                    new Vector3(foot.x, 0.04f, -0.05f), new Vector3(foot.x, 0.04f, ToeLength), 0.045f);
            }

            var description = new HumanDescription
            {
                human = bones.Select(kv => new HumanBone
                {
                    boneName = kv.Value.name, humanName = HumanTrait.BoneName[(int)kv.Key],
                    limit = new HumanLimit { useDefaultValues = true },
                }).ToArray(),
                skeleton = root.GetComponentsInChildren<Transform>().Select(t => new SkeletonBone
                {
                    name = t.name, position = t.localPosition, rotation = t.localRotation, scale = t.localScale,
                }).ToArray(),
                upperArmTwist = 0.5f, lowerArmTwist = 0.5f, upperLegTwist = 0.5f, lowerLegTwist = 0.5f,
                armStretch = 0.05f, legStretch = 0.05f, feetSpacing = 0f, hasTranslationDoF = false,
            };
            Avatar avatar = AvatarBuilder.BuildHumanAvatar(root, description);
            avatar.name = Name + "_Avatar";
            if (!avatar.isValid || !avatar.isHuman)
            {
                Object.DestroyImmediate(root);
                throw new System.InvalidOperationException("Could not build the mannequin's humanoid avatar");
            }
            Animator animator = root.AddComponent<Animator>();
            animator.avatar = avatar;
            animator.applyRootMotion = false;

            if (placeAtPerformer) Place(root.transform, s, warnings);
            return animator;
        }

        static void Place(Transform t, SceneFile s, List<string> warnings)
        {
            SceneFile.Performer p = s.performer;
            if (p?.position != null)
            {
                Vector3 facing = p.facing != null ? Axes.Position(p.facing) : Vector3.back;
                facing.y = 0f;
                t.SetPositionAndRotation(Axes.Position(p.position),
                    facing.sqrMagnitude > 1e-6f ? Quaternion.LookRotation(facing) : Quaternion.identity);
                return;
            }
            warnings?.Add(NoPerformerWarning);
            SceneFile.CameraKey key = s.camera?.frames?.FirstOrDefault();
            if (key == null) return;
            Vector3 camPos = Axes.Position(key.position), forward = Axes.Position(key.forward);
            forward.y = 0f;
            forward = forward.sqrMagnitude > 1e-6f ? forward.normalized : Vector3.forward;
            Vector3 at = camPos + 3f * forward;
            at.y = 0f;
            t.SetPositionAndRotation(at, Quaternion.LookRotation(-forward));
        }
    }
}
