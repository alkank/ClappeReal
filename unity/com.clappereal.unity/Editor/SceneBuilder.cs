using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ClappeReal.Editor
{
    public class BuildResult
    {
        public string ScenePath;
        public string Folder;
        public List<string> Warnings = new List<string>();
        public int CoverFrame;
    }

    /// <summary>Stage 1's output folder to a saved Unity scene: Room, Film_Camera, Character and their assets in
    /// Assets/ClappeReal/&lt;clip&gt;_&lt;yyyyMMdd_HHmmss&gt;/.</summary>
    public static class SceneBuilder
    {
        public const string Root = "Assets/ClappeReal";
        public const string NoMotionWarning = "no motion.json (stage 1 ran without --motion): the character does not move";

        public static string SafeName(string name)
        {
            string s = new string((name ?? "clip").Select(c => char.IsLetterOrDigit(c) || c == '-' || c == '_' ? c : '_').ToArray());
            return string.IsNullOrEmpty(s.Trim('_')) ? "clip" : s;
        }

        public static BuildResult Build(string stage1OutDir, string clipName)
        {
            var r = new BuildResult();
            SceneFile scene = SceneFile.Load(Path.Combine(stage1OutDir, "scene.json"));
            string characterPath = Path.Combine(stage1OutDir, "character", "character.json");
            CharacterFile character = File.Exists(characterPath) ? CharacterFile.Load(characterPath) : null;
            string motionPath = Path.Combine(stage1OutDir, "motion.json");
            MotionFile motion = File.Exists(motionPath) ? MotionFile.Load(motionPath) : null;
            if (motion != null)
            {
                List<string> problems = motion.Validate();
                if (problems.Count > 0) throw new InvalidDataException("motion.json is not valid: " + string.Join("; ", problems.Take(3)));
                if (motion.warnings != null) r.Warnings.AddRange(motion.warnings);
            }
            else r.Warnings.Add(NoMotionWarning);
            float fps = scene.clip.fps > 0f ? scene.clip.fps : 24f;
            r.CoverFrame = scene.performer?.frame ?? scene.clip.shot[0];

            string name = SafeName(clipName);
            r.Folder = $"{Root}/{name}_{DateTime.Now:yyyyMMdd_HHmmss}";
            for (int n = 2; AssetDatabase.IsValidFolder(r.Folder); n++) r.Folder = $"{Root}/{name}_{DateTime.Now:yyyyMMdd_HHmmss}_{n}";
            if (!AssetDatabase.IsValidFolder(Root)) AssetDatabase.CreateFolder("Assets", "ClappeReal");
            AssetDatabase.CreateFolder(Root, Path.GetFileName(r.Folder));
            string Asset(string file) => $"{r.Folder}/{file}";

            // Unity opens no scene additively beside an untitled one (a fresh editor, the test runner): then build in
            // a single scene and give back the titled scenes that were open, or an empty one. Callers that may hold
            // unsaved work ask the user to save first.
            SceneSetup[] setup = EditorSceneManager.GetSceneManagerSetup();
            bool untitled = Enumerable.Range(0, SceneManager.sceneCount).Any(i => string.IsNullOrEmpty(SceneManager.GetSceneAt(i).path));
            Scene previous = SceneManager.GetActiveScene();
            Scene built = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, untitled ? NewSceneMode.Single : NewSceneMode.Additive);
            SceneManager.SetActiveScene(built);
            try
            {
                var sun = new GameObject("Sun").AddComponent<Light>();
                sun.type = LightType.Directional;
                sun.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

                Material roomMat = Materials.Gray("Room", 0.75f, r.Warnings);
                Material bodyMat = Materials.Gray("Character", 0.5f, r.Warnings);
                AssetDatabase.CreateAsset(roomMat, Asset("Room.mat"));
                AssetDatabase.CreateAsset(bodyMat, Asset("Character.mat"));

                var room = new GameObject("Room").transform;
                foreach (SceneFile.Part p in scene.parts ?? Array.Empty<SceneFile.Part>())
                {
                    GameObject cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    cube.name = p.name;
                    cube.transform.SetParent(room, false);
                    cube.transform.SetPositionAndRotation(Axes.Position(p.center), Quaternion.Euler(0f, -p.yaw_deg, 0f));
                    cube.transform.localScale = new Vector3(p.size[0], p.size[2], p.size[1]);
                    cube.GetComponent<Renderer>().sharedMaterial = roomMat;
                }

                Camera cam = CameraBuilder.Build(scene, fps, motion, out AnimationClip camClip);
                AssetDatabase.CreateAsset(camClip, Asset("Film_Camera.anim"));
                cam.gameObject.AddComponent<Animator>().runtimeAnimatorController =
                    AnimatorController.CreateAnimatorControllerAtPathWithClip(Asset("Film_Camera.controller"), camClip);
                cam.tag = "MainCamera";

                Animator body = CharacterBuilder.Build(character, scene, motion?.hip_height_m, bodyMat, r.Warnings, motion == null);
                AssetDatabase.CreateAsset(body.avatar, Asset("Character_Avatar.asset"));
                if (motion != null)
                {
                    AnimationClip clip = MotionClip.Build(motion, body);
                    AssetDatabase.CreateAsset(clip, Asset("Character_Motion.anim"));
                    body.runtimeAnimatorController =
                        AnimatorController.CreateAnimatorControllerAtPathWithClip(Asset("Character.controller"), clip);
                }

                r.ScenePath = Asset(name + ".unity");
                if (!EditorSceneManager.SaveScene(built, r.ScenePath)) throw new IOException("Could not save " + r.ScenePath);
                AssetDatabase.SaveAssets();
            }
            finally
            {
                if (untitled) Restore(setup);
                else
                {
                    if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                    EditorSceneManager.CloseScene(built, true);
                }
            }
            return r;
        }

        static void Restore(SceneSetup[] setup)
        {
            SceneSetup[] titled = setup.Where(x => !string.IsNullOrEmpty(x.path) && File.Exists(x.path)).ToArray();
            if (titled.Length == 0)
            {
                EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                return;
            }
            if (!titled.Any(x => x.isActive)) titled[0].isActive = true;
            if (!titled.Any(x => x.isLoaded)) titled[0].isLoaded = true;
            EditorSceneManager.RestoreSceneManagerSetup(titled);
        }
    }
}
