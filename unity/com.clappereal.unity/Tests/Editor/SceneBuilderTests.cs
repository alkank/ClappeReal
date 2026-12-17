using System.IO;
using System.Linq;
using System.Runtime.CompilerServices;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ClappeReal.Editor.Tests
{
    public class SceneBuilderTests
    {
        static string Here([CallerFilePath] string file = "") => Path.GetDirectoryName(file);
        static string Out => Path.Combine(Here(), "Data", "out");

        string folder;
        string tempOut;

        [TearDown]
        public void TearDown()
        {
            if (folder != null) AssetDatabase.DeleteAsset(folder);
            if (tempOut != null) Directory.Delete(tempOut, true);
            folder = tempOut = null;
        }

        static GameObject Find(Scene s, string name) =>
            s.GetRootGameObjects().First(g => g.name == name);

        static AnimationClip ClipOf(GameObject g) => g.GetComponent<Animator>().runtimeAnimatorController.animationClips[0];

        static float[] KeyTimes(AnimationClip clip, System.Type type, string property) =>
            AnimationUtility.GetEditorCurve(clip, EditorCurveBinding.FloatCurve("", type, property)).keys
                .Select(k => k.time).ToArray();

        [Test]
        public void Build_SampleOut_CreatesRoomCameraCharacter()
        {
            BuildResult r = SceneBuilder.Build(Out, "sample");
            folder = r.Folder;
            Assert.IsTrue(File.Exists(r.ScenePath), r.ScenePath);
            Assert.AreEqual(10, r.CoverFrame);

            Scene s = EditorSceneManager.OpenScene(r.ScenePath, OpenSceneMode.Single);
            try
            {
                Transform room = Find(s, "Room").transform;
                Assert.AreEqual(3, room.childCount);
                Transform wall = room.Find("wall_back");
                Assert.AreEqual(new Vector3(4f, 3f, 0.1f), wall.localScale);
                Assert.AreEqual(new Vector3(0f, 1.5f, 4f), wall.position);
                Assert.AreEqual(-30f, Mathf.DeltaAngle(0f, room.Find("table_0").eulerAngles.y), 1e-3f);

                AnimationClip cam = ClipOf(Find(s, "Film_Camera"));
                CollectionAssert.AreEqual(new[] { 0f, 3f / 24f }, KeyTimes(cam, typeof(Transform), "m_LocalPosition.x"));

                GameObject character = Find(s, "Character");
                Assert.IsTrue(character.GetComponent<Animator>().avatar.isHuman);
                Assert.AreEqual(4, KeyTimes(ClipOf(character), typeof(Animator), "RootT.y").Length);
            }
            finally
            {
                EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            }
        }

        [Test]
        public void NoPerformer_FallbackWarning()
        {
            tempOut = Path.Combine(Path.GetTempPath(), "clappe_noperformer");
            Directory.CreateDirectory(tempOut);
            string text = File.ReadAllText(Path.Combine(Out, "scene.json"));
            int at = text.IndexOf("\"performer\"");
            File.WriteAllText(Path.Combine(tempOut, "scene.json"), text.Substring(0, at) + "\"checks\": {}}");

            BuildResult r = SceneBuilder.Build(tempOut, "noperformer");
            folder = r.Folder;
            StringAssert.Contains("3 m in front of the camera", string.Join(" | ", r.Warnings));
            StringAssert.Contains("motion.json", string.Join(" | ", r.Warnings));
        }
    }
}
