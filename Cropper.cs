using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;
using SixLabors.ImageSharp.Processing;

namespace RotCrop;

public sealed record CropBox(int X, int Y, int Width, int Height);
public sealed record CropResult(Image<Rgba32> Image, CropBox Box);

/// <summary>
/// The core of the instrument: rotate a square crop, then take the largest
/// centered square that contains only observed pixels — no fill.
/// </summary>
public static class Cropper
{
    /// <summary>
    /// Side of the largest centered axis-aligned square that fits inside a
    /// square of side <paramref name="side"/> rotated by
    /// <paramref name="angleDegrees"/>.
    /// side' = side / (sin a + cos a), where a is the angle reduced to [0, 90).
    /// At 0/90/180/270 the crop is the whole square; at 45 it is side / sqrt(2).
    /// </summary>
    public static double InscribedCropSide(double side, double angleDegrees)
    {
        double a = angleDegrees % 90.0;
        if (a < 0) a += 90.0;
        double r = a * Math.PI / 180.0;
        return side / (Math.Sin(r) + Math.Cos(r));
    }

    /// <summary>
    /// One burst element: take the center square of <paramref name="source"/>,
    /// rotate it by <paramref name="angleDegrees"/>, crop the inscribed square,
    /// and optionally resize to a uniform <paramref name="size"/>.
    /// The returned <see cref="CropBox"/> is in output-image coordinates.
    /// </summary>
    public static CropResult RotatedCrop(Image<Rgba32> source, double angleDegrees, int? size)
    {
        int side = Math.Min(source.Width, source.Height);
        int sx = (source.Width - side) / 2;
        int sy = (source.Height - side) / 2;

        using var square = source.Clone(ctx => ctx.Crop(new Rectangle(sx, sy, side, side)));

        // Rotate expands the canvas to fit the rotated square; the corners
        // of the expanded canvas are transparent. The inscribed crop below
        // stays inside the observed pixels.
        square.Mutate(ctx => ctx.Rotate((float)angleDegrees));

        double cropSide = InscribedCropSide(side, angleDegrees);
        int crop = Math.Max(1, (int)Math.Floor(cropSide));
        int ox = (square.Width - crop) / 2;
        int oy = (square.Height - crop) / 2;
        var box = new CropBox(ox, oy, crop, crop);

        var result = square.Clone(ctx => ctx.Crop(new Rectangle(ox, oy, crop, crop)));

        if (size.HasValue && size.Value > 0 && crop != size.Value)
        {
            double scale = (double)size.Value / crop;
            result.Mutate(ctx => ctx.Resize(size.Value, size.Value));
            box = new CropBox(
                (int)Math.Round(box.X * scale),
                (int)Math.Round(box.Y * scale),
                size.Value, size.Value);
        }

        return new CropResult(result, box);
    }
}
