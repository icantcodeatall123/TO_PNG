#!/usr/bin/env python3
"""Quality and behavior tests for ToPNG.exe.

Runs the real ToPNG.exe under Mono. A stand-in "magick.exe" forwards to the
system ImageMagick, so the test covers the converter's own logic (arguments,
color handling, frames, names, errors, concurrency) plus the pixel results.
"""
import json, os, shutil, subprocess, sys, time, glob, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = "/tmp/topng_test"
APP = os.path.join(WORK, "app")
INP = os.path.join(WORK, "in")
REF = os.path.join(WORK, "ref")
TRACE = os.path.join(WORK, "trace.log")
LOG = os.path.expanduser("~/.local/share/ToPNG/errors.log")
ICC = "/usr/share/color/icc/ghostscript"
P3 = os.path.join(ROOT, "installer", "profiles", "DisplayP3.icc")

results = []


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def must(cmd):
    r = sh(cmd)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd}\n{r.stderr}")
    return r.stdout


def info(path, fmt):
    return sh(f'identify -quiet -format "{fmt}" "{path}[0]"').stdout.strip()


def png_header(path):
    with open(path, "rb") as f:
        b = f.read(26)
    w = int.from_bytes(b[16:20], "big"); h = int.from_bytes(b[20:24], "big")
    depth = b[24]
    ctype = {0: "Gray", 2: "RGB", 3: "Palette", 4: "GrayA", 6: "RGBA"}[b[25]]
    return w, h, depth, ctype


def ae(a, b):
    """Number of pixels that differ at all (16-bit precision)."""
    r = sh(f'compare -metric AE "{a}" "{b}" null:')
    try:
        return int(float(r.stderr.split()[0]))
    except Exception:
        return r.stderr.strip()


def psnr(a, b):
    r = sh(f'compare -metric PSNR "{a}" "{b}" null:')
    s = r.stderr.split()[0]
    return float("inf") if s in ("inf", "0") else float(s)


def check(name, ok, detail):
    results.append({"test": name, "pass": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + " :: " + detail)


def skip(name, detail):
    results.append({"test": name, "pass": None, "detail": detail})
    print("SKIP " + name + " :: " + detail)


def setup():
    shutil.rmtree(WORK, ignore_errors=True)
    for d in (APP, INP, REF, os.path.join(APP, "magick")):
        os.makedirs(d, exist_ok=True)
    if os.path.exists(LOG):
        os.remove(LOG)
    shutil.copy(os.path.join(ROOT, "build", "ToPNG.exe"), APP)
    shutil.copy(f"{ICC}/srgb.icc", os.path.join(APP, "magick", "sRGB.icc"))
    shutil.copy(P3, os.path.join(APP, "magick", "DisplayP3.icc"))
    wrapper = os.path.join(APP, "magick", "magick.exe")
    with open(wrapper, "w") as f:
        f.write(f"""#!/bin/sh
echo "$$ start $(date +%s.%N)" >> {TRACE}
if [ "$1" = identify ]; then shift; identify "$@"; rc=$?; else convert "$@"; rc=$?; fi
echo "$$ end $(date +%s.%N)" >> {TRACE}
exit $rc
""")
    os.chmod(wrapper, 0o755)


def make_inputs():
    c = lambda s: must(s)
    os.chdir(INP)
    # Photo-like base images: fractal texture plus hard edges and fine text.
    c('convert -seed 7 -size 1200x800 plasma:fractal -blur 0x1 '
      '-fill "#c03020" -draw "circle 300,300 300,420" -fill "#20a040" -draw "rectangle 700,150 1000,450" '
      '-font DejaVu-Sans -pointsize 28 -fill white -annotate +60+760 "Fine detail 0123456789" '
      '-alpha off -depth 16 base16.png')
    c('convert base16.png -depth 8 base8.png')
    c(f'convert base8.png -profile {ICC}/srgb.icc base8_srgb.png')

    # 1. JPEG, sRGB profile, EXIF orientation 6 (phone held sideways), camera tag.
    c(f'convert base8.png -profile {ICC}/srgb.icc -quality 92 photo.jpg')
    c('exiftool -q -overwrite_original -Orientation#=6 -Make=TestCam photo.jpg')

    # 2-3. HEIC 8-bit and 10-bit with Display P3 ICC.
    c('heif-enc -q 90 base8.png -o phone8.heic')
    c(f'convert base16.png -profile {P3} base16_p3.png')
    c('heif-enc -q 90 -b 10 base16_p3.png -o phone10.heic')
    # 4. HEIC tagged Display P3 by CICP numbers only.
    c('heif-enc -q 90 --colour_primaries 12 --transfer_characteristic 13 --matrix_coefficients 6 base8.png -o cicp_p3.heic')
    # 5. AVIF.
    c('heif-enc -q 80 base8.png -o pic.avif')

    # 6-7. CMYK JPEG with and without an embedded profile.
    c(f'convert base8_srgb.png -intent Relative -black-point-compensation -profile {ICC}/default_cmyk.icc -quality 95 cmyk_icc.jpg')
    c('convert cmyk_icc.jpg +profile "*" cmyk_noicc.jpg')

    # 8-10. TIFFs: 16-bit RGBA, 16-bit gray, 3 pages.
    c('convert base16.png \\( +clone -channel R -separate +channel -level 20%,80% \\) -alpha off -compose CopyOpacity -composite -depth 16 -compress zip deep16_alpha.tif')
    c('convert base16.png -colorspace Gray -depth 16 gray16.tif')
    c('convert base8.png \\( base8.png -negate \\) \\( base8.png -rotate 180 \\) pages.tif')

    # 11. Layered Photoshop file. First image is the composite.
    c('convert -size 400x300 xc:"#3366cc" -fill "#ffcc00" -draw "circle 200,150 200,250" layered_comp.png')
    c('convert layered_comp.png \\( -size 400x300 xc:"#3366cc" \\) \\( -size 200x200 xc:"#ffcc00" -page +100+50 \\) layered.psd')

    # 12. Animated GIF stored as optimized partial frames.
    c('convert -size 200x150 xc:white -fill red -draw "rectangle 10,10 60,60" f0.png')
    c('convert f0.png -fill blue -draw "rectangle 100,40 150,90" f1.png')
    c('convert f1.png -fill green -draw "circle 50,110 50,140" f2.png')
    c('convert f2.png -fill black -draw "rectangle 160,100 190,140" f3.png')
    c('convert -delay 20 f0.png f1.png f2.png f3.png -layers optimize anim.gif')

    # 13. Lossless WebP, BMP, TGA, JPEG 2000.
    c('convert base8.png -define webp:lossless=true lossless.webp')
    c('convert base8.png pic_bmp.bmp')
    c('convert base8.png pic_tga.tga')
    c('convert base8.png -quality 0 pic_jp2.jp2')

    # 14. SVG 2 x 1 inch.
    with open("drawing.svg", "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="2in" height="1in" viewBox="0 0 200 100">'
                '<circle cx="50" cy="50" r="40" fill="#e33"/><rect x="110" y="10" width="80" height="80" fill="#36f"/></svg>')

    # 15. Windows icon with 9 sizes.
    shutil.copy(os.path.join(ROOT, "assets", "icon.ico"), "app.ico")

    # 16. File name with brackets, percent sign, accent.
    shutil.copy("photo.jpg", "IMG [1] 100%d ü.jpeg")

    # 17. Broken file.
    with open("broken.heic", "wb") as f:
        f.write(os.urandom(5000))

    # 18. Concurrency set.
    os.makedirs("many", exist_ok=True)
    for i in range(8):
        shutil.copy("phone8.heic", f"many/copy{i}.heic")


def run_topng(*files, wait=True):
    p = subprocess.Popen(["mono", os.path.join(APP, "ToPNG.exe"), *files],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if wait:
        out, err = p.communicate(timeout=600)
        return p.returncode, err.decode()
    return p


def tests():
    os.chdir(INP)

    # Unit test of the color decisions (runs the C# code through a tiny test host).
    unit = must(f'mono {WORK}/unit.exe')
    for line in unit.strip().splitlines():
        ok, name, detail = line.split("|", 2)
        check("args: " + name, ok == "PASS", detail)

    rc, err = run_topng(f"{INP}/photo.jpg")
    w, h, d, t = png_header("photo.png")
    must('convert photo.jpg -auto-orient ' + f'{REF}/photo.png')
    check("JPEG phone photo rotated upright", (w, h) == (800, 1200), f"{w}x{h} (source stored 1200x800, EXIF says rotate 90)")
    check("JPEG keeps 8-bit (no fake 16-bit)", d == 8, f"{d}-bit {t}")
    check("JPEG pixels identical to decoded source", ae(f"{REF}/photo.png", "photo.png") == 0, f"differing pixels: {ae(f'{REF}/photo.png', 'photo.png')}")
    icc = info("photo.png", "%[icc:description]")
    check("JPEG color profile kept", "sRGB" in icc or "srgb" in icc.lower(), f"ICC: {icc}")
    make = sh('exiftool -s3 -Make photo.png').stdout.strip()
    check("JPEG camera metadata kept", make == "TestCam", f"Make: {make}")
    orient = sh('exiftool -s3 -n -Orientation photo.png').stdout.strip()
    check("Orientation tag reset after rotating", orient in ("", "1"), f"Orientation tag: {orient or 'none'}")

    rc, err = run_topng(f"{INP}/phone8.heic", f"{INP}/phone10.heic", f"{INP}/cicp_p3.heic", f"{INP}/pic.avif")
    for src, bits in (("phone8", 8), ("phone10", 10)):
        out = f"{src}.png"
        if not os.path.exists(out):
            check(f"HEIC {bits}-bit converts", False, "no output"); continue
        w, h, d, t = png_header(out)
        must(f'heif-convert {src}.heic {REF}/{src}_heifdec.png >/dev/null')
        p = psnr(f"{REF}/{src}_heifdec.png", out)
        check(f"HEIC {bits}-bit converts", (w, h) == (1200, 800), f"{w}x{h}, {d}-bit {t}")
        check(f"HEIC {bits}-bit matches libheif's own decoder", p > 50, f"PSNR {p:.1f} dB vs heif-convert (over 50 dB = no visible difference)")
        if bits == 10:
            check("HEIC 10-bit gives 16-bit PNG", d == 16, f"{d}-bit (Ubuntu's older ImageMagick 6 was used here; see notes)")
            icc = info(out, "%[icc:description]")
            check("HEIC Display P3 profile kept", "P3" in icc, f"ICC: {icc or 'none'}")
    if os.path.exists("pic.png"):
        must(f'heif-convert pic.avif {REF}/avif_heifdec.png >/dev/null')
        check("AVIF converts and matches libheif", psnr(f"{REF}/avif_heifdec.png", "pic.png") > 50, f"PSNR {psnr(f'{REF}/avif_heifdec.png', 'pic.png'):.1f} dB")
    else:
        check("AVIF converts", False, "no output")

    rc, err = run_topng(f"{INP}/cmyk_icc.jpg", f"{INP}/cmyk_noicc.jpg")
    w, h, d, t = png_header("cmyk_icc.png")
    must(f'jpgicc -t1 -b -o {ICC}/srgb.icc -q 100 cmyk_icc.jpg {REF}/cmyk_lcms.jpg')
    must(f'convert cmyk_icc.jpg -colorspace sRGB {REF}/cmyk_naive.png')
    p_ours = psnr("base8_srgb.png", "cmyk_icc.png")
    p_naive = psnr("base8_srgb.png", f"{REF}/cmyk_naive.png")
    check("CMYK with profile becomes RGB", t in ("RGB", "RGBA", "Palette"), f"{t}, {d}-bit")
    check("CMYK color converted through its profile", p_ours > p_naive + 3, f"closeness to original RGB: {p_ours:.1f} dB with profile vs {p_naive:.1f} dB naive")
    check("CMYK output tagged sRGB", "srgb" in info("cmyk_icc.png", "%[icc:description]").lower(), info("cmyk_icc.png", "%[icc:description]"))
    w, h, d, t = png_header("cmyk_noicc.png")
    check("CMYK without profile still converts", t in ("RGB", "RGBA", "Palette"), f"{t}, {d}-bit")

    rc, err = run_topng(f"{INP}/deep16_alpha.tif", f"{INP}/gray16.tif", f"{INP}/pages.tif")
    w, h, d, t = png_header("deep16_alpha.png")
    check("16-bit TIFF with transparency stays 16-bit RGBA", (d, t) == (16, "RGBA"), f"{d}-bit {t}")
    check("16-bit TIFF pixels identical", ae("deep16_alpha.tif", "deep16_alpha.png") == 0, f"differing pixels: {ae('deep16_alpha.tif', 'deep16_alpha.png')}")
    w, h, d, t = png_header("gray16.png")
    check("16-bit grayscale stays 16-bit gray", (d, t) == (16, "Gray"), f"{d}-bit {t}")
    check("16-bit grayscale pixels identical", ae("gray16.tif", "gray16.png") == 0, f"differing pixels: {ae('gray16.tif', 'gray16.png')}")
    pages = sorted(glob.glob("pages-*.png"))
    check("3-page TIFF gives 3 numbered PNGs", [os.path.basename(p) for p in pages] == ["pages-001.png", "pages-002.png", "pages-003.png"], ", ".join(pages))
    diffs = [ae(f"pages.tif[{i}]", p) for i, p in enumerate(pages)]
    check("Each TIFF page identical", all(x == 0 for x in diffs), f"differing pixels per page: {diffs}")

    rc, err = run_topng(f"{INP}/layered.psd")
    outs = sorted(glob.glob("layered*.png"))
    outs = [o for o in outs if o != "layered_comp.png"]
    check("Layered PSD gives one flattened PNG", outs == ["layered.png"], ", ".join(outs))
    if os.path.exists("layered.png"):
        check("PSD composite pixels identical", ae("layered_comp.png", "layered.png") == 0, f"differing pixels: {ae('layered_comp.png', 'layered.png')}")

    rc, err = run_topng(f"{INP}/anim.gif")
    frames = sorted(glob.glob("anim-*.png"))
    check("Animated GIF gives one PNG per frame", len(frames) == 4, ", ".join(frames))
    sizes = [png_header(f)[:2] for f in frames]
    check("GIF frames are full size (not partial patches)", all(s == (200, 150) for s in sizes), str(sizes))
    must(f'convert anim.gif -coalesce {REF}/gif-%d.png')
    diffs = [ae(f"{REF}/gif-{i}.png", f) for i, f in enumerate(frames)]
    check("GIF frames match the GIF's own full frames", all(x == 0 for x in diffs), f"differing pixels per frame: {diffs}")

    rc, err = run_topng(f"{INP}/lossless.webp", f"{INP}/pic_bmp.bmp", f"{INP}/pic_tga.tga", f"{INP}/pic_jp2.jp2")
    for src in ("lossless.webp", "pic_bmp.bmp", "pic_tga.tga", "pic_jp2.jp2"):
        out = os.path.splitext(src)[0] + ".png"
        d = ae(src, out) if os.path.exists(out) else "no output"
        check(f"{os.path.splitext(src)[1][1:].upper()} pixels identical to decoded source", d == 0, f"differing pixels: {d}")

    rc, err = run_topng(f"{INP}/drawing.svg")
    if os.path.exists("drawing.png"):
        w, h, d, t = png_header("drawing.png")
        transparent = info("drawing.png", "%[opaque]") == "false"
        check("SVG converts with transparent background", transparent, f"{w}x{h} {t}")
        skip("SVG size at 300 dpi", f"got {w}x{h}: Ubuntu's ImageMagick 6 passes SVG to rsvg-convert without the dpi. The Windows build renders SVG itself and applies -density (coders/svg.c).")
    else:
        check("SVG rendered at 300 dpi", False, "no output: " + open(LOG).read()[-300:] if os.path.exists(LOG) else "no output")

    rc, err = run_topng(f"{INP}/app.ico")
    outs = sorted(glob.glob("app*.png"))
    w, h, d, t = png_header("app.png") if os.path.exists("app.png") else (0, 0, 0, "")
    check("Icon gives only its largest size", outs == ["app.png"] and (w, h) == (256, 256), f"{outs} {w}x{h} {t}")

    rc, err = run_topng(f"{INP}/IMG [1] 100%d ü.jpeg")
    check("Odd file name ([ ] % ü) works", os.path.exists("IMG [1] 100%d ü.png"), str(glob.glob("IMG*.png")))

    rc, err = run_topng(f"{INP}/photo.jpg")
    check("Second run makes 'photo (1).png'", os.path.exists("photo (1).png") and ae("photo.png", "photo (1).png") == 0, str(sorted(glob.glob("photo*.png"))))

    rc, err = run_topng(f"{INP}/broken.heic")
    logged = os.path.exists(LOG) and "broken.heic" in open(LOG, encoding="utf-8").read()
    check("Broken file: no PNG, error logged, no crash", not os.path.exists("broken.png") and logged and rc == 0, f"exit {rc}, logged: {logged}")

    leftovers = glob.glob("/tmp/ToPNG/*")
    check("Temp folders cleaned up", not leftovers, f"{len(leftovers)} left")

    # Concurrency: 8 processes at once, like selecting 8 files in Explorer.
    if os.path.exists(TRACE):
        os.remove(TRACE)
    procs = [run_topng(f"{INP}/many/copy{i}.heic", wait=False) for i in range(8)]
    for p in procs:
        p.wait(timeout=600)
    made = sorted(glob.glob("many/*.png"))
    check("8 files at once all convert", len(made) == 8, f"{len(made)} PNGs")
    events = []
    for line in open(TRACE):
        pid, kind, t = line.split()
        events.append((float(t), 1 if kind == "start" else -1))
    cur = peak = 0
    for _, delta in sorted(events):
        cur += delta; peak = max(peak, cur)
    skip("At most 2 conversions at the same time", f"peak here {peak}: Mono cannot share a named semaphore between processes (checked separately). On Windows it is a kernel object shared by all processes.")


def build_unit_host():
    src = os.path.join(WORK, "unit.cs")
    with open(src, "w") as f:
        f.write(r'''
using System; using System.Linq;
static class Unit {
  static void T(string name, bool ok, string detail) { Console.WriteLine((ok ? "PASS" : "FAIL") + "|" + name + "|" + detail); }
  static void Main() {
    string d = "/m";
    string a;
    a = ToPng.BuildArguments(".cr3", "/w/in.cr3", "/w/out.png", null, d);
    T("Camera RAW uses the RAW decoder", a.StartsWith("\"dng:/w/in.cr3\""), a);
    a = ToPng.BuildArguments(".raw", "/w/in.raw", "/w/out.png", null, d);
    T(".raw files use the RAW decoder", a.StartsWith("\"dng:/w/in.raw\""), a);
    a = ToPng.BuildArguments(".psd", "/w/in.psd", "/w/out.png", "sRGB|icc,xmp|", d);
    T("PSD reads the flattened composite", a.StartsWith("\"/w/in.psd[0]\"") && !a.Contains("-profile"), a);
    a = ToPng.BuildArguments(".jpg", "/w/in.jpg", "/w/out.png", "CMYK|exif,icc|", d);
    T("CMYK + ICC converts with profile", a.Contains("-intent Relative -black-point-compensation -profile \"/m/sRGB.icc\""), a);
    a = ToPng.BuildArguments(".tif", "/w/in.tif", "/w/out.png", "CMYK||", d);
    T("CMYK without ICC uses plain conversion", a.Contains("-colorspace sRGB") && !a.Contains("-profile"), a);
    a = ToPng.BuildArguments(".heic", "/w/in.heic", "/w/out.png", "sRGB|exif|12/13/6/1", d);
    T("HEIC tagged P3 by CICP gets P3 profile", a.Contains("-profile \"/m/DisplayP3.icc\""), a);
    a = ToPng.BuildArguments(".heic", "/w/in.heic", "/w/out.png", "sRGB|icc,exif|12/13/6/1", d);
    T("HEIC with its own ICC is left alone", !a.Contains("-profile"), a);
    a = ToPng.BuildArguments(".avif", "/w/in.avif", "/w/out.png", "sRGB||1/13/6/1", d);
    T("sRGB CICP needs no profile", !a.Contains("-profile"), a);
    a = ToPng.BuildArguments(".gif", "/w/in.gif", "/w/out.png", null, d);
    T("GIF frames are coalesced", a.Contains("-coalesce"), a);
    a = ToPng.BuildArguments(".svg", "/w/in.svg", "/w/out.png", null, d);
    T("SVG at 300 dpi, transparent", a.StartsWith("-density 300 -background none"), a);
    a = ToPng.BuildArguments(".jpg", "/w/in.jpg", "/w/out.png", "sRGB|exif,icc|", d);
    T("Every conversion orients and drops canvas offsets", a.EndsWith("-auto-orient +repage \"/w/out.png\""), a);
    T("No resize, quality or depth options anywhere", !new[]{"-resize","-quality","-depth","-strip"}.Any(x => a.Contains(x)), a);
  }
}''')
    must(f'mcs -r:System.Core.dll -out:{WORK}/unit.exe -main:Unit {ROOT}/src/ToPNG.cs {src}')


if __name__ == "__main__":
    setup()
    build_unit_host()
    make_inputs()
    tests()
    with open(os.path.join(WORK, "results.json"), "w") as f:
        json.dump(results, f, indent=1)
    failed = [r for r in results if r["pass"] is False]
    skipped = [r for r in results if r["pass"] is None]
    print(f"\n{len(results) - len(failed) - len(skipped)} passed, {len(failed)} failed, {len(skipped)} not testable here")
    sys.exit(1 if failed else 0)
