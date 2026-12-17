using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace ClappeReal.Editor
{
    /// <summary>Plain gray materials for the render pipeline the project uses.</summary>
    public static class Materials
    {
        public const string HdrpWarning = "HDRP is not supported yet: materials may look wrong and no cover is rendered";

        public static bool IsHdrp
        {
            get
            {
                RenderPipelineAsset rp = GraphicsSettings.currentRenderPipeline;
                return rp != null && rp.GetType().Name.Contains("HDRenderPipeline");
            }
        }

        /// <summary>URP Lit, or Built-in Standard; HDRP adds <see cref="HdrpWarning"/> once and gets HDRP/Lit.</summary>
        public static Material Gray(string name, float shade, List<string> warnings)
        {
            Shader shader;
            if (GraphicsSettings.currentRenderPipeline == null) shader = Shader.Find("Standard");
            else if (IsHdrp)
            {
                if (warnings != null && !warnings.Contains(HdrpWarning)) warnings.Add(HdrpWarning);
                shader = Shader.Find("HDRP/Lit");
            }
            else shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");

            var color = new Color(shade, shade, shade, 1f);
            var m = new Material(shader) { name = name, color = color };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", color);
            return m;
        }
    }
}
