using System.IO;
using System.IO.Compression;
var input = args[0];
var output = args[1];
var data = File.ReadAllBytes(input);
try {
    using var br = new BrotliStream(new MemoryStream(data), CompressionMode.Decompress);
    using var ms = new MemoryStream();
    br.CopyTo(ms);
    var outBytes = ms.ToArray();
    File.WriteAllBytes(output, outBytes);
    Console.WriteLine($"OK {outBytes.Length}");
} catch (Exception e) {
    Console.WriteLine($"FAIL {e.GetType().Name}: {e.Message}");
}
