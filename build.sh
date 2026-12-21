#!/bin/sh
# Builds build/ToPNG.exe and build/ToPNG-Setup.exe on Linux.
#
# Needs: mono-mcs, nsis, and two files that are not kept in git because of their size:
#   IM_DIR  folder of the unpacked ImageMagick portable build
#           (ImageMagick-<version>-portable-Q16-HDRI-x64.7z from the ImageMagick GitHub releases)
#   VCOMP   path to the x64 vcomp140.dll (Microsoft Visual C++ OpenMP runtime, needed by magick.exe)
#
# Example: IM_DIR=~/im VCOMP=~/vcomp140.dll ./build.sh
set -e
cd "$(dirname "$0")"
: "${IM_DIR:?Set IM_DIR to the unpacked ImageMagick portable folder}"
: "${VCOMP:?Set VCOMP to the x64 vcomp140.dll}"

mkdir -p build
mcs -target:winexe -optimize+ -r:System.Core.dll -win32icon:assets/icon.ico -out:build/ToPNG.exe src/ToPNG.cs

P=installer/payload
rm -rf "$P/magick" && mkdir -p "$P/magick"
cp build/ToPNG.exe "$P/"
for f in magick.exe colors.xml configure.xml delegates.xml english.xml locale.xml log.xml \
         mime.xml policy.xml thresholds.xml type.xml type-ghostscript.xml sRGB.icc; do
  cp "$IM_DIR/$f" "$P/magick/"
done
cp "$IM_DIR/LICENSE.txt" "$P/magick/ImageMagick-LICENSE.txt"
cp "$IM_DIR/NOTICE.txt" "$P/magick/ImageMagick-NOTICE.txt"
cp "$VCOMP" "$P/magick/vcomp140.dll"
cp installer/profiles/DisplayP3.icc "$P/magick/"

makensis -V2 installer/ToPNG.nsi
echo "Built build/ToPNG-Setup.exe"
