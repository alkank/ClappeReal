using UnityEditor;
using UnityEngine;

namespace ClappeReal.Editor
{
    /// <summary>The end-of-run summary, with the cover and stage 1's folder one click away.</summary>
    public class SummaryWindow : EditorWindow
    {
        [SerializeField] string text;
        [SerializeField] string cover;
        [SerializeField] string outDir;
        Vector2 scroll;

        public static void Open(string text, string cover, string outDir)
        {
            var w = GetWindow<SummaryWindow>(true, "ClappeReal", true);
            w.text = text;
            w.cover = cover;
            w.outDir = outDir;
            w.minSize = new Vector2(520, 260);
            w.Show();
        }

        void OnGUI()
        {
            scroll = EditorGUILayout.BeginScrollView(scroll);
            EditorGUILayout.SelectableLabel(text ?? "", EditorStyles.wordWrappedLabel, GUILayout.ExpandHeight(true));
            EditorGUILayout.EndScrollView();
            using (new EditorGUILayout.HorizontalScope())
            {
                GUI.enabled = !string.IsNullOrEmpty(cover);
                if (GUILayout.Button("Open cover")) EditorUtility.OpenWithDefaultApp(cover);
                GUI.enabled = !string.IsNullOrEmpty(outDir);
                if (GUILayout.Button("Show stage-1 files")) EditorUtility.RevealInFinder(outDir);
                GUI.enabled = true;
                if (GUILayout.Button("Close")) Close();
            }
        }
    }
}
