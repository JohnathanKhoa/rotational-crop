using RotCrop;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;

// rotcrop — a small instrument for rotational burst crops.
//   rotcrop --input <file|folder> [--angles 0,45,...] [--size N] [--out <dir>]
//   rotcrop --self-test
//   rotcrop --help

if (args.Length == 0 || args.Contains("--help") || args.Contains("-h"))
{
    Console.WriteLine("rotcrop — rotational burst crops for vision training/eval data");
    Console.WriteLine();
    Console.WriteLine("  rotcrop --input <file|folder> [--angles 0,45,...] [--size N] [--out <dir>]");
    Console.WriteLine("  rotcrop --self-test");
    Console.WriteLine("  rotcrop --help");
    Console.WriteLine();
    Console.WriteLine("  --input   an image file, or a folder of images (.png .jpg .jpeg .bmp .webp)");
    Console.WriteLine("  --angles  comma-separated degrees, default 0,45,90,135,180,225,270,315");
    Console.WriteLine("  --size    resize every crop to this square size (omit = native inscribed size)");
    Console.WriteLine("  --out     output directory (default ./rotcrop-out, or <folder>/rotcrop-out)");
    Console.WriteLine();
    Console.WriteLine("For each input and angle: rotate the center square, crop the largest");
    Console.WriteLine("centered square of observed pixels — side = s / (sin a + cos a) — and");
    Console.WriteLine("write <name>_a<angle>.png plus manifest.json and index.html.");
    return 0;
}

if (args.Contains("--self-test"))
{
    return SelfTest.Run();
}

var options = CliOptions.Parse(args);
if (options is null)
{
    Console.Error.WriteLine("error: could not parse arguments. See --help.");
    return 1;
}

var inputs = Inputs.Resolve(options.Input);
if (inputs.Count == 0)
{
    Console.Error.WriteLine($"error: no supported images found at '{options.Input}'.");
    return 1;
}

Directory.CreateDirectory(options.OutDir);
var records = new List<CropRecord>();
var errors = new List<string>();

foreach (var input in inputs)
{
    string sourceSha;
    Image<Rgba32>? image;
    try
    {
        sourceSha = Hash.FileSha256(input);
        image = Image.Load<Rgba32>(input);
    }
    catch (Exception ex)
    {
        errors.Add($"{input}: {ex.Message}");
        continue;
    }

    using (image)
    {
        var baseName = Path.GetFileNameWithoutExtension(input);
        foreach (var angle in options.Angles)
        {
            var result = Cropper.RotatedCrop(image, angle, options.Size);
            using var cropped = result.Image;
            var outName = $"{baseName}_{AngleLabel(angle)}.png";
            var outPath = Path.Combine(options.OutDir, outName);
            cropped.SaveAsPng(outPath);
            records.Add(new CropRecord(
                Source: Path.GetFileName(input),
                SourceSha256: sourceSha,
                Angle: angle,
                Crop: result.Box,
                OutputSize: new ImageSize(cropped.Width, cropped.Height),
                OutputFile: outName,
                OutputSha256: Hash.FileSha256(outPath)));
        }
    }
    Console.WriteLine($"{Path.GetFileName(input)}: {options.Angles.Count} crops -> {options.OutDir}");
}

records.Sort((a, b) =>
{
    int c = string.CompareOrdinal(a.Source, b.Source);
    return c != 0 ? c : a.Angle.CompareTo(b.Angle);
});

var manifestPath = Path.Combine(options.OutDir, "manifest.json");
File.WriteAllText(manifestPath, Manifest.ToJson(records));
Gallery.Write(Path.Combine(options.OutDir, "index.html"), records);
Console.WriteLine($"manifest: {manifestPath}");
Console.WriteLine($"gallery: {Path.Combine(options.OutDir, "index.html")}");

foreach (var e in errors) Console.Error.WriteLine($"warning: skipped {e}");
return errors.Count == inputs.Count ? 2 : 0;

static string AngleLabel(double angle) =>
    angle == Math.Truncate(angle)
        ? $"a{(int)angle:000}"
        : $"a{angle.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture).Replace(".", "p").Replace("-", "m")}";
