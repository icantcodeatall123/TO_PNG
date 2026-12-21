using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading;

[assembly: AssemblyTitle("TO PNG")]
[assembly: AssemblyProduct("TO PNG")]
[assembly: AssemblyDescription("Converts images to PNG from the Explorer right-click menu")]
[assembly: AssemblyVersion("1.0.1.0")]
[assembly: AssemblyFileVersion("1.0.1.0")]

// Built as a Windows (GUI-subsystem) app so that Explorer starts it with no console window.
static class ToPng
{
    static readonly string LogDir = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ToPNG");

    // ImageMagick reads ".raw" as headerless pixel data unless the camera-raw decoder is named.
    static readonly HashSet<string> CameraRaw = new HashSet<string> {
        ".dng", ".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".orf", ".rw2",
        ".raf", ".pef", ".srw", ".x3f", ".3fr", ".iiq", ".erf", ".kdc", ".mrw", ".raw" };

    // Only these containers can hold CMYK pixels.
    static readonly HashSet<string> MaybeCmyk = new HashSet<string> {
        ".jpg", ".jpeg", ".jpe", ".jfif", ".tif", ".tiff", ".psd", ".psb", ".jp2", ".j2k" };

    // These can carry their color space as CICP numbers in place of an ICC profile.
    static readonly HashSet<string> MaybeCicp = new HashSet<string> {
        ".heic", ".heif", ".hif", ".avif" };

    [STAThread]
    static int Main(string[] args)
    {
        AppDomain.CurrentDomain.UnhandledException += (s, e) => Log("ERROR crash: " + e.ExceptionObject);
        Log("Start, " + args.Length + " file(s): " + string.Join(" | ", args));

        string magick = FindMagick();
        if (magick == null)
        {
            Log("ERROR magick.exe not found next to " + AppDomain.CurrentDomain.BaseDirectory + ". Reinstall TO PNG.");
            return 1;
        }

        // Explorer starts one copy of this program per selected file. ImageMagick already uses
        // every CPU core for one image, so more than two at a time only adds RAM pressure
        // (a 50 MP RAW needs about 1 GB while it decodes).
        using (var gate = new Semaphore(2, 2, @"Local\ToPNG.Convert"))
        {
            gate.WaitOne();
            try
            {
                foreach (string file in args)
                    ConvertOne(magick, file);
            }
            finally
            {
                gate.Release();
            }
        }
        return 0;
    }

    static string FindMagick()
    {
        string bundled = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "magick", "magick.exe");
        if (File.Exists(bundled)) return bundled;
        foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            try
            {
                string p = Path.Combine(dir.Trim(), "magick.exe");
                if (File.Exists(p)) return p;
            }
            catch (ArgumentException) { }
        }
        return null;
    }

    static void ConvertOne(string magick, string source)
    {
        if (!File.Exists(source))
        {
            Log("ERROR file not found: " + source);
            return;
        }

        // ImageMagick reads "[...]" in a file name as a frame selector and "%d" as a number
        // pattern. A copy with a plain name avoids both, and the PNG only appears next to the
        // source when it is complete.
        string work = Path.Combine(Path.GetTempPath(), "ToPNG", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(work);
        try
        {
            string ext = Path.GetExtension(source).ToLowerInvariant();
            string input = Path.Combine(work, "in" + ext);
            File.Copy(source, input);

            string probe = null;
            if (MaybeCmyk.Contains(ext) || MaybeCicp.Contains(ext))
            {
                string probeErr;
                probe = Run(magick, "identify -ping -quiet -format \"%[colorspace]|%[profiles]|%[heic:cicp]\\n\" "
                                    + Quote(input + "[0]"), out probeErr);
            }

            string profileDir = Path.GetDirectoryName(magick);
            string err;
            Run(magick, BuildArguments(ext, input, Path.Combine(work, "out.png"), probe, profileDir), out err);

            var outputs = Directory.GetFiles(work, "out*.png").OrderBy(FrameIndex).ToList();
            if (outputs.Count == 0)
            {
                Log("ERROR no PNG made from " + source);
                return;
            }

            // An icon holds the same picture at several sizes. Only the largest is wanted.
            if (ext == ".ico" || ext == ".cur")
                outputs = new List<string> { outputs.OrderByDescending(PngPixelCount).First() };

            string folder = Path.GetDirectoryName(source);
            string baseName = Path.GetFileNameWithoutExtension(source);
            for (int i = 0; i < outputs.Count; i++)
            {
                string target = FreeName(folder, outputs.Count == 1 ? baseName : baseName + "-" + (i + 1).ToString("D3"));
                File.Move(outputs[i], target);
                Log("Made " + target);
            }
        }
        catch (Exception ex)
        {
            Log("ERROR " + source + ": " + ex);
        }
        finally
        {
            try { Directory.Delete(work, true); } catch { }
        }
    }

    internal static string BuildArguments(string ext, string input, string output, string probe, string profileDir)
    {
        var a = new List<string>();

        if (ext == ".svg" || ext == ".svgz")
        {
            // Vectors have no pixel size of their own. 300 dpi gives a sharp raster.
            a.Add("-density 300");
            a.Add("-background none");
        }

        string spec = input;
        if (CameraRaw.Contains(ext)) spec = "dng:" + spec;
        // [0] is the flattened composite. Without it every Photoshop layer becomes its own PNG.
        if (ext == ".psd" || ext == ".psb") spec += "[0]";
        a.Add(Quote(spec));

        // Animation frames are often stored as small changed patches. Coalesce rebuilds full frames.
        if (ext == ".gif" || ext == ".webp") a.Add("-coalesce");

        a.AddRange(ColorArguments(probe, profileDir));

        // PNG has no reliable orientation tag support, so rotate the pixels (a lossless step).
        a.Add("-auto-orient");
        // RAW and some TIFF/GIF files carry canvas offsets that would end up as odd PNG chunks.
        a.Add("+repage");
        a.Add(Quote(output));
        return string.Join(" ", a);
    }

    internal static IEnumerable<string> ColorArguments(string probe, string profileDir)
    {
        if (string.IsNullOrWhiteSpace(probe)) yield break;
        string[] p = probe.Trim().Split('\n')[0].Trim().Split('|');
        string colorspace = p[0];
        bool hasIcc = p.Length > 1 && p[1].Split(',').Any(n => n.Trim().Equals("icc", StringComparison.OrdinalIgnoreCase));
        string cicp = p.Length > 2 ? p[2] : "";

        if (colorspace.Equals("CMYK", StringComparison.OrdinalIgnoreCase))
        {
            if (hasIcc)
            {
                // Same rendering Photoshop uses by default for CMYK to RGB.
                yield return "-intent Relative";
                yield return "-black-point-compensation";
                yield return "-profile " + Quote(Path.Combine(profileDir, "sRGB.icc"));
            }
            else
            {
                // No source profile to convert from. PNG cannot store CMYK.
                yield return "-colorspace sRGB";
            }
        }
        else if (!hasIcc && cicp.StartsWith("12/13/"))
        {
            // Display P3 tagged by CICP numbers only. ImageMagick does not write CICP into PNG,
            // so without an ICC profile viewers would show the colors as dull sRGB.
            yield return "-profile " + Quote(Path.Combine(profileDir, "DisplayP3.icc"));
        }
    }

    static int FrameIndex(string file)
    {
        string n = Path.GetFileNameWithoutExtension(file);
        int dash = n.LastIndexOf('-');
        int i;
        return dash >= 0 && int.TryParse(n.Substring(dash + 1), out i) ? i : -1;
    }

    static long PngPixelCount(string file)
    {
        var b = new byte[24];
        using (var f = File.OpenRead(file)) f.Read(b, 0, 24);
        long w = (b[16] << 24) | (b[17] << 16) | (b[18] << 8) | b[19];
        long h = (b[20] << 24) | (b[21] << 16) | (b[22] << 8) | b[23];
        return w * h;
    }

    // Never overwrite: "photo.png", then "photo (1).png", and so on.
    static string FreeName(string folder, string baseName)
    {
        string p = Path.Combine(folder, baseName + ".png");
        for (int n = 1; File.Exists(p); n++)
            p = Path.Combine(folder, baseName + " (" + n + ").png");
        return p;
    }

    static string Run(string exe, string arguments, out string stderr)
    {
        var psi = new ProcessStartInfo(exe, arguments)
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardError = true,
            RedirectStandardOutput = true,
        };
        Log("Run magick " + arguments);
        using (var p = Process.Start(psi))
        {
            // Read stderr on another thread so that a full pipe buffer cannot block magick.
            var err = p.StandardError.ReadToEndAsync();
            string stdout = p.StandardOutput.ReadToEnd();
            p.WaitForExit();
            stderr = err.Result;
            Log("  exit " + p.ExitCode + (stdout.Trim().Length > 0 ? ", output: " + stdout.Trim() : "")
                + (stderr.Trim().Length > 0 ? ", errors: " + stderr.Trim() : ""));
            return stdout;
        }
    }

    static string Quote(string s)
    {
        return "\"" + s + "\"";
    }

    // Every run is logged, not only failures: with no window, the log is the only way to see
    // whether Explorer started the program and what it passed in.
    static void Log(string message)
    {
        string line = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " [" + Process.GetCurrentProcess().Id + "] "
                      + message + Environment.NewLine;
        string path = Path.Combine(LogDir, "ToPNG.log");
        // Several copies run at once (one per selected file) and append to the same log.
        for (int attempt = 0; attempt < 20; attempt++)
        {
            try
            {
                Directory.CreateDirectory(LogDir);
                var info = new FileInfo(path);
                if (info.Exists && info.Length > 1024 * 1024)
                    File.Copy(path, Path.Combine(LogDir, "ToPNG.old.log"), true);
                using (var f = new FileStream(path, info.Exists && info.Length > 1024 * 1024 ? FileMode.Create : FileMode.Append,
                                              FileAccess.Write, FileShare.Read))
                {
                    byte[] bytes = Encoding.UTF8.GetBytes(line);
                    f.Write(bytes, 0, bytes.Length);
                }
                return;
            }
            catch (IOException) { Thread.Sleep(25); }
            catch { return; }
        }
    }
}
