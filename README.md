<img src="assets/icon.ico" width="64" alt="TO PNG icon">

# TO PNG

Right-click any image in Windows File Explorer and choose **TO PNG**. A full-quality PNG appears next to it. No window opens, there are no settings, and it works on one file or a hundred.

## Download

Get **ToPNG-Setup.exe** from the [latest release](../../releases/latest).

1. Run `ToPNG-Setup.exe`. It installs for your user account only, so it does not ask for admin rights.
2. The installer is not code-signed, so Windows SmartScreen may say "Windows protected your PC". Click **More info**, then **Run anyway**.
3. On Windows 11, keep **Show TO PNG on the first right-click** checked if you want TO PNG in the main menu instead of under "Show more options". This turns the full right-click menu back on for all files and restarts File Explorer once.

Requires 64-bit Windows 10 or 11. Everything it needs is bundled, so nothing else is downloaded.

## Use

Select one or more images, right-click, choose **TO PNG**.

- `photo.heic` becomes `photo.png` in the same folder.
- Existing files are never overwritten. A second conversion makes `photo (1).png`.
- Animated GIF/WebP and multi-page TIFF files give one PNG per frame: `name-001.png`, `name-002.png`, ...
- Every run is logged to `%LOCALAPPDATA%\ToPNG\ToPNG.log`. If a file cannot be converted, the reason is there.

## What "full quality" means here

PNG compression never removes detail, so the goal is to carry everything the source has into the PNG:

| Source | PNG |
|---|---|
| 8-bit (most JPEG, WebP, GIF) | 8-bit, pixel-for-pixel the decoded image |
| 10/12-bit HEIC and AVIF, 16-bit TIFF, camera RAW | 16-bit |
| Color profile (sRGB, Display P3, Adobe RGB...) | Kept |
| CMYK (print files) | Converted to sRGB through the file's own profile, the way Photoshop does it |
| Transparency | Kept |
| EXIF / camera data | Kept |
| Sideways phone photos | Rotated upright (lossless) |
| Layered PSD | The flattened image |
| SVG | Rendered at 300 dpi with a transparent background |
| Icon (.ico) | The largest size |

Nothing is resized, sharpened or re-compressed.

## Supported files

HEIC, HEIF, HIF, AVIF, JXL, JPG, JPEG, JPE, JFIF, WebP, GIF, BMP, DIB, TIF, TIFF, ICO, CUR, JP2, J2K, TGA, DDS, QOI, PSD, PSB, EXR, HDR, SVG, SVGZ, PCX, PPM, PGM, PBM, PNM, and camera RAW: DNG, CR2, CR3, CRW, NEF, NRW, ARW, SRF, SR2, ORF, RW2, RAF, PEF, SRW, X3F, 3FR, IIQ, ERF, KDC, MRW, RAW.

## Uninstall

Settings > Apps > Installed apps > TO PNG > Uninstall. This removes the menu item and all files, and puts the compact Windows 11 menu back if the installer changed it.

## How it works

`src/ToPNG.cs` is a small .NET Framework 4.8 program with no console window. Explorer starts it once per selected file. It copies the file to a temp folder (so odd characters in names cannot confuse the image engine), runs the bundled [ImageMagick](https://imagemagick.org) 7 on it, and moves the finished PNG next to the original. At most two conversions run at the same time, because ImageMagick already uses every CPU core for one image.

The installer (`installer/ToPNG.nsi`, built with NSIS) writes the menu item under `HKCU\Software\Classes\SystemFileAssociations\<ext>\shell\ToPNG` for each supported extension.

## Build from source

On Linux with `mono-devel` and `nsis`:

```sh
IM_DIR=/path/to/unpacked/ImageMagick-portable-Q16-HDRI-x64 VCOMP=/path/to/vcomp140.dll ./build.sh
```

See the top of `build.sh` for where to get those two inputs. The result is `build/ToPNG-Setup.exe`.

Releases are built by GitHub Actions (`.github/workflows/release.yml`). When a push to `main` changes `CHANGELOG.md` and its top version has no release yet, the workflow downloads the pinned ImageMagick build and runtime DLL, checks their SHA-256 against the tested files, builds the installer, and publishes the release.

## Tests

`tests/run_tests.py` runs the real `ToPNG.exe` under Mono against generated test images and checks pixels, bit depth, color profiles, orientation, frame handling, file naming and error handling. The last run is in `tests/last_results.json` (51 passed, 0 failed, 2 that need Windows to check).

## Third-party components

The installer bundles ImageMagick (ImageMagick License), Microsoft's `vcomp140.dll` OpenMP runtime (Visual C++ redistributable), and a Display P3 ICC profile from [Compact ICC Profiles](https://github.com/saucecontrol/Compact-ICC-Profiles) (CC0). See `installer/payload/THIRD-PARTY.txt`.
