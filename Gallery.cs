using System.Net;
using System.Text;

namespace RotCrop;

/// <summary>
/// A static gallery page for the burst: one section per source image, a grid
/// of its crops with angle and size under each. Plain HTML + CSS, no script,
/// so the page is viewable anywhere the outputs are.
/// </summary>
public static class Gallery
{
    public static string Build(IReadOnlyList<CropRecord> records)
    {
        var sb = new StringBuilder();
        sb.AppendLine("<!DOCTYPE html>");
        sb.AppendLine("<html lang=\"en\"><head><meta charset=\"utf-8\">");
        sb.AppendLine("<title>rotcrop burst</title>");
        sb.AppendLine("<style>");
        sb.AppendLine("body{background:#14110c;color:#ede4d7;font-family:system-ui,sans-serif;margin:2rem}");
        sb.AppendLine("h1{font-size:1.4rem}h2{font-size:1.1rem;color:#f5a623;margin-top:2rem}");
        sb.AppendLine(".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:1rem}");
        sb.AppendLine("figure{margin:0;background:#1f1812;padding:.6rem;border:1px solid #3a2f26}");
        sb.AppendLine("img{width:100%;display:block}figcaption{font-size:.8rem;color:#8a7a6b;margin-top:.4rem}");
        sb.AppendLine("</style></head><body>");
        sb.AppendLine("<h1>rotcrop burst</h1>");

        foreach (var group in records.GroupBy(r => r.Source, StringComparer.Ordinal))
        {
            sb.AppendLine($"<h2>{WebUtility.HtmlEncode(group.Key)}</h2>");
            sb.AppendLine("<div class=\"grid\">");
            foreach (var r in group)
            {
                sb.AppendLine("<figure>");
                sb.AppendLine($"<img src=\"{WebUtility.HtmlEncode(r.OutputFile)}\" alt=\"{WebUtility.HtmlEncode(r.OutputFile)}\">");
                sb.AppendLine($"<figcaption>{r.Angle}&deg; &middot; {r.OutputSize.Width}&times;{r.OutputSize.Height} &middot; {WebUtility.HtmlEncode(r.OutputFile)}</figcaption>");
                sb.AppendLine("</figure>");
            }
            sb.AppendLine("</div>");
        }

        sb.AppendLine("</body></html>");
        return sb.ToString();
    }

    public static void Write(string path, IReadOnlyList<CropRecord> records) =>
        File.WriteAllText(path, Build(records));
}
