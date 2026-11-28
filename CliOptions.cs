namespace RotCrop;

public sealed record CliOptions(string Input, IReadOnlyList<double> Angles, int? Size, string OutDir)
{
    public static readonly IReadOnlyList<double> DefaultAngles =
        new double[] { 0, 45, 90, 135, 180, 225, 270, 315 };

    public static CliOptions? Parse(string[] args)
    {
        string? input = null;
        IReadOnlyList<double>? angles = null;
        int? size = null;
        string? outDir = null;

        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--input" when i + 1 < args.Length:
                    input = args[++i];
                    break;
                case "--angles" when i + 1 < args.Length:
                    try
                    {
                        angles = args[++i].Split(',')
                            .Select(s => double.Parse(s.Trim(), System.Globalization.CultureInfo.InvariantCulture))
                            .ToArray();
                    }
                    catch
                    {
                        return null;
                    }
                    break;
                case "--size" when i + 1 < args.Length:
                    if (!int.TryParse(args[++i], out var s) || s <= 0) return null;
                    size = s;
                    break;
                case "--out" when i + 1 < args.Length:
                    outDir = args[++i];
                    break;
                default:
                    return null;
            }
        }

        if (input is null) return null;
        if (angles is not null && angles.Count == 0) return null;
        return new CliOptions(input, angles ?? DefaultAngles, size, outDir ?? DefaultOutDir(input));
    }

    private static string DefaultOutDir(string input) =>
        Directory.Exists(input)
            ? Path.Combine(input, "rotcrop-out")
            : Path.Combine(Directory.GetCurrentDirectory(), "rotcrop-out");
}

public static class Inputs
{
    private static readonly string[] Extensions = { ".png", ".jpg", ".jpeg", ".bmp", ".webp" };

    public static List<string> Resolve(string input)
    {
        if (File.Exists(input)) return new List<string> { input };
        if (!Directory.Exists(input)) return new List<string>();
        return Directory.GetFiles(input)
            .Where(f => Extensions.Contains(Path.GetExtension(f).ToLowerInvariant()))
            .OrderBy(f => f, StringComparer.Ordinal)
            .ToList();
    }
}
