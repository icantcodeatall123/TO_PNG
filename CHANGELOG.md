# Changelog

## 1.0.0 - 2026-12-21

First release.

- "TO PNG" item in the Explorer right-click menu for 54 image file types, including HEIC, AVIF, JPEG XL, WebP, TIFF, PSD, SVG and camera RAW.
- Converts with no window. Works on one file or many at once.
- Keeps full bit depth, color profile, transparency and metadata. Rotates phone photos upright.
- Converts CMYK images through their color profile. Gives HEIC/AVIF images tagged Display P3 by CICP an ICC profile.
- Animated GIF/WebP and multi-page TIFF give one full PNG per frame. Icons give the largest size only.
- Per-user installer with no admin prompt. Optional full right-click menu on Windows 11. Clean uninstall.
- Bundles ImageMagick 7.1.2-38 (Q16-HDRI, x64).
- Releases are built and published by GitHub Actions.
