namespace RotCrop;

/// <summary>
/// Built-in self-check for the one piece of math the whole instrument stands
/// on: the inscribed-square size. Run with: rotcrop --self-test
/// No test framework, no extra dependency — the instrument checks itself.
/// </summary>
public static class SelfTest
{
    public static int Run()
    {
        int failures = 0;

        void Check(string name, double actual, double expected, double tolerance = 1e-9)
        {
            bool ok = Math.Abs(actual - expected) <= tolerance;
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")} {name}: {actual} (expected {expected})");
            if (!ok) failures++;
        }

        Check("0 deg", Cropper.InscribedCropSide(1000, 0), 1000);
        Check("90 deg", Cropper.InscribedCropSide(1000, 90), 1000);
        Check("180 deg", Cropper.InscribedCropSide(1000, 180), 1000);
        Check("270 deg", Cropper.InscribedCropSide(1000, 270), 1000);
        Check("45 deg", Cropper.InscribedCropSide(1000, 45), 1000 / Math.Sqrt(2), 1e-6);
        Check("30 deg", Cropper.InscribedCropSide(1000, 30), 1000 / (0.5 + Math.Sqrt(3) / 2), 1e-6);
        Check("60 deg", Cropper.InscribedCropSide(1000, 60), 1000 / (Math.Sqrt(3) / 2 + 0.5), 1e-6);

        // 45 degrees is the minimum on [0, 90].
        double min = Enumerable.Range(0, 91).Select(a => Cropper.InscribedCropSide(1000, a)).Min();
        bool minOk = Math.Abs(min - 1000 / Math.Sqrt(2)) < 1e-6;
        Console.WriteLine($"{(minOk ? "PASS" : "FAIL")} minimum at 45 deg: {min}");
        if (!minOk) failures++;

        // A negative angle wraps to the same inscribed square as its positive equal.
        Check("-45 deg == 315 deg",
            Cropper.InscribedCropSide(1000, -45),
            Cropper.InscribedCropSide(1000, 315));

        Console.WriteLine(failures == 0 ? "self-test: all passed" : $"self-test: {failures} failure(s)");
        return failures == 0 ? 0 : 1;
    }
}
