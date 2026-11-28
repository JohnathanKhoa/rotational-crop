using System.Text.Json;

namespace RotCrop;

public sealed record ImageSize(int Width, int Height);

/// <summary>
/// One line of the manifest: everything needed to reproduce one crop and to
/// tell, later, whether a crop is the one you think it is. The manifest is
/// deterministic — same inputs, same bytes — so it carries no timestamp.
/// </summary>
public sealed record CropRecord(
    string Source,
    string SourceSha256,
    double Angle,
    CropBox Crop,
    ImageSize OutputSize,
    string OutputFile,
    string OutputSha256);

public static class Manifest
{
    private static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    public static string ToJson(IReadOnlyList<CropRecord> records) =>
        JsonSerializer.Serialize(records, Options);
}
