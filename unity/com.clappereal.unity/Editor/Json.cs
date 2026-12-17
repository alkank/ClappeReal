using System.IO;
using System.Text;
using Newtonsoft.Json;

namespace ClappeReal.Editor
{
    /// <summary>Reads stage 1's JSON files (UTF-8, snake_case fields as written by Python).</summary>
    static class Json
    {
        public static T Load<T>(string path) => JsonConvert.DeserializeObject<T>(File.ReadAllText(path, Encoding.UTF8));
    }
}
