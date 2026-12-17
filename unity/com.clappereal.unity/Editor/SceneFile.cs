namespace ClappeReal.Editor
{
    /// <summary>scene.json, version 1 (see docs/scene-format.md).</summary>
    public class SceneFile
    {
        public int version;
        public Clip clip;
        public string units;
        public string axes;
        public Part[] parts;
        public CameraTrack camera;
        public Performer performer;

        public class Clip
        {
            public string video;
            public float fps;
            public int frame_count;
            public int[] size;
            public int[] frames_used;
            public int[] shot;
        }

        public class Part
        {
            public string name;
            public string kind;
            public string label;
            public float[] center;
            public float[] size;
            public float yaw_deg;
        }

        public class CameraTrack
        {
            public float sensor_width_mm;
            public float sensor_height_mm;
            public CameraKey[] frames;
        }

        public class CameraKey
        {
            public int frame;
            public float[] position;
            public float[] forward;
            public float[] up;
            public float focal_mm;
        }

        public class Performer
        {
            public int frame;
            public float[] position;
            public float[] facing;
        }

        public static SceneFile Load(string path) => Json.Load<SceneFile>(path);
    }
}
