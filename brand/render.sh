#!/usr/bin/env bash
# Renders the Pluma images of the macOS app into brand/macos, each under the
# upstream path of the file it replaces; ci/area_brand.py copies them over the
# upstream checkout. Run it after a source changes and commit the result: the
# CI has no renderer.
#
# Needs rsvg-convert (librsvg), ImageMagick 7 (magick) and Python 3.
#
# The sources, Pluma's own (none is Telegram's art):
#   svg/macos-icon.svg      the app icon of older macOS, the mark on a white
#                           body with the system shadow (Pluma Desktop's
#                           brand/svg/macos-icon.svg);
#   svg/macos-mark.svg      the mark alone on the 1024 canvas of Icon
#                           Composer (Pluma Desktop's brand/svg/macos-mark.svg);
#   Icon.icon/icon.json     the macOS 26 icon: that mark on white, no glass,
#                           shadow or specular (Pluma Desktop's Icon.icon);
#   svg/pluma-mark-mono.svg the mark in black, for template images (Pluma iOS's
#                           brand/pluma-mark-mono.svg, the brand kit's);
#   tgs.py                  the mark as a still sticker animation (Pluma iOS's
#                           brand/tgs.py).
set -euo pipefail
cd "$(dirname "$0")"

for tool in rsvg-convert magick python3; do
	if ! command -v "$tool" >/dev/null; then
		echo "render: $tool is missing (librsvg, ImageMagick 7, Python 3)" >&2
		exit 1
	fi
done

out=macos
rm -rf "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# The <path> elements of the mono mark, in the 512 grid of the brand kit.
mono=$(grep -o '<path [^>]*/>' svg/pluma-mark-mono.svg)
white=${mono//#000000/#FFFFFF}

# The mark (its viewBox 64 80 392 336, centre 260,248) scaled to a width and
# centred on a point: mark_at CX CY WIDTH PATHS.
mark_at() {
	awk -v cx="$1" -v cy="$2" -v w="$3" 'BEGIN {
		s = w / 392
		printf "<g transform=\"translate(%.4f %.4f) scale(%.6f)\">", cx - 260 * s, cy - 248 * s, s
	}'
	printf '%s</g>' "$4"
}

# An SVG document of a size in points: svg NAME WIDTH HEIGHT CONTENT.
svg() {
	printf '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="0 0 %s %s">%s</svg>\n' \
		"$2" "$3" "$2" "$3" "$4" >"$tmp/$1.svg"
}

# A PNG of an SVG with its alpha channel and no time stamps, so the same
# source gives the same bytes: png SVG WIDTH HEIGHT OUT.
png() {
	mkdir -p "$(dirname "$4")"
	rsvg-convert -w "$2" -h "$3" "$1" |
		magick - -strip -define png:exclude-chunks=date,time "PNG32:$4"
}

# png at 1x and 2x of a size in points: png2 SVG WIDTH HEIGHT OUT1 OUT2.
png2() {
	png "$1" "$2" "$3" "$4"
	png "$1" $(($2 * 2)) $(($3 * 2)) "$5"
}

assets=$out/Telegram-Mac/Assets.xcassets

# The app icon of macOS before 26, the sizes of upstream's AppIcon.appiconset
# (its Contents.json names them by pixels: Logo_32 is 16 pt at 2x, Logo_32-1
# 32 pt at 1x, and so on).
icons=$assets/AppIcon.appiconset
for spec in Logo_16:16 Logo_32:32 Logo_32-1:32 Logo_64:64 Logo_128:128 Logo_256:256 Logo_256-1:256 \
	Logo_512:512 Logo_512-1:512 Logo_1024:1024; do
	png svg/macos-icon.svg "${spec#*:}" "${spec#*:}" "$icons/${spec%:*}.png"
done

# The icon of macOS 26 (Icon Composer): the mark on white, as Pluma Desktop's.
icon=$out/Telegram-Mac/AppIcon.icon
mkdir -p "$icon/Assets"
cp Icon.icon/icon.json "$icon/icon.json"
png svg/macos-mark.svg 1024 1024 "$icon/Assets/mark.png"

# The menu bar icon, a template image the system tints (16 pt, upstream's
# size). The share extension's catalog must hold the same bytes
# (tools/share-assets/share_assets.py check).
svg status 16 16 "$(mark_at 8 8 15.5 "$mono")"
png2 "$tmp/status.svg" 16 16 "$assets/StatusIcon.imageset/StatusIcon.png" "$assets/StatusIcon.imageset/StatusIcon@2x.png"
mkdir -p "$out/TelegramShare/Assets.xcassets/StatusIcon.imageset"
cp "$assets/StatusIcon.imageset/StatusIcon.png" "$assets/StatusIcon.imageset/StatusIcon@2x.png" \
	"$out/TelegramShare/Assets.xcassets/StatusIcon.imageset/"

# The centre of the login QR code, which the app tints with the accent: a disc
# with the mark cut out of it (black in the mask hides), as upstream's disc
# with the plane.
svg qrlogo 60 60 "<defs><mask id=\"m\"><rect width=\"60\" height=\"60\" fill=\"#FFFFFF\"/>$(mark_at 30 30 35 "$mono")</mask></defs><circle cx=\"30\" cy=\"30\" r=\"30\" fill=\"#000000\" mask=\"url(#m)\"/>"
png2 "$tmp/qrlogo.svg" 60 60 "$assets/Icon_loginQRCap.imageset/qrlogo.png" "$assets/Icon_loginQRCap.imageset/qrlogo@2x.png"

# The badge of a message the app cannot show: the mark in white, which the
# app tints.
svg unsupported 44 44 "$(mark_at 22 22 26 "$white")"
png2 "$tmp/unsupported.svg" 44 44 "$assets/Icon_Unsupported_Foreground.imageset/Unsupported Foreground.png" \
	"$assets/Icon_Unsupported_Foreground.imageset/Unsupported Foreground@2x.png"

# The app's row in a feature list (AboutFeatureModals), tinted with the
# accent.
svg option 30 30 "$(mark_at 15 15 24 "$mono")"
png2 "$tmp/option.svg" 30 30 "$assets/Icon_Option_Telegram.imageset/telegram_30.png" \
	"$assets/Icon_Option_Telegram.imageset/telegram_30@2x.png"

# The animations of the logo: plain (the decoration of round videos and QR
# Studio stickers) and on a graphite disc (the login screen and the invite QR
# screen, which do not follow the theme). Still marks, as Pluma iOS's
# PlaneLogoPlain.tgs and PlaneLogo.tgs.
mkdir -p "$assets/PlaneLogoPlain.dataset" "$out/Resources/tgs"
python3 -I tgs.py svg/pluma-mark-mono.svg "$assets/PlaneLogoPlain.dataset/PlaneLogoPlain.tgs" --color FFFFFF
python3 -I tgs.py svg/pluma-mark-mono.svg "$out/Resources/tgs/login_airplane.tgs" --color FFFFFF --disc 111111

echo "render: $(find "$out" -type f | wc -l | tr -d ' ') files in brand/$out"
