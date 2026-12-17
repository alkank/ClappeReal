using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace ClappeReal.Editor
{
    /// <summary>cover.jpg: the film frame beside the open scene seen through Film_Camera at the same frame.</summary>
    public static class Cover
    {
        /// <summary>Samples every animated object of the open scene at <paramref name="time"/> and renders Film_Camera
        /// to a PNG of the film's size.</summary>
        public static void Render(Camera filmCamera, float time, string png, int width, int height)
        {
            AnimationMode.StartAnimationMode();
            RenderTexture rt = null;
            Texture2D tex = null;
            RenderTexture before = filmCamera.targetTexture;
            try
            {
                AnimationMode.BeginSampling();
                foreach (GameObject root in SceneManager.GetActiveScene().GetRootGameObjects())
                foreach (Animator a in root.GetComponentsInChildren<Animator>())
                    if (a.runtimeAnimatorController != null && a.runtimeAnimatorController.animationClips.Length > 0)
                        AnimationMode.SampleAnimationClip(a.gameObject, a.runtimeAnimatorController.animationClips[0], time);
                AnimationMode.EndSampling();

                rt = new RenderTexture(width, height, 24);
                tex = new Texture2D(width, height, TextureFormat.RGB24, false);
                filmCamera.aspect = (float)width / height;
                filmCamera.targetTexture = rt;
                filmCamera.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
                File.WriteAllBytes(png, tex.EncodeToPNG());
            }
            finally
            {
                RenderTexture.active = null;
                filmCamera.targetTexture = before;
                filmCamera.ResetAspect();
                AnimationMode.StopAnimationMode();
                if (rt != null) Object.DestroyImmediate(rt);
                if (tex != null) Object.DestroyImmediate(tex);
            }
        }

        /// <summary>Renders the open scene and runs stage 1's cover step. Returns cover.jpg's path, or null with a
        /// warning added: the run goes on without a cover.</summary>
        public static string Make(string folder, string video, SceneFile scene, int frame, string outDir, List<string> warnings)
        {
            if (Materials.IsHdrp) return null;  // the build already warned
            try
            {
                Camera cam = GameObject.Find(CameraBuilder.Name)?.GetComponent<Camera>();
                if (cam == null) throw new IOException("Film_Camera is not in the open scene");
                int h = scene.clip.size != null && scene.clip.size.Length == 2 ? scene.clip.size[0] : 720;
                int w = scene.clip.size != null && scene.clip.size.Length == 2 ? scene.clip.size[1] : 1280;
                string png = Path.Combine(outDir, "unity_view.png"), jpg = Path.Combine(outDir, "cover.jpg");
                Render(cam, (frame - scene.clip.shot[0]) / scene.clip.fps, png, w, h);
                if (!Stage1Runner.RunQuick(folder, Jobs.CoverArguments(video, frame, png, jpg), out string output) || !File.Exists(jpg))
                    throw new IOException(output.Trim());
                return jpg;
            }
            catch (System.Exception e)
            {
                warnings.Add("no cover: " + e.Message);
                return null;
            }
        }
    }
}
