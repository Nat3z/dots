#!/usr/bin/env bash
# Pre-blur the current wallpaper for hyprlock and the fade curtain (both must
# show the same pixels). Skips the work if the cached image is up to date.
# Blur strength: BLUR (sigma, in pixels at quarter size). Darkness: DIM.
set -eu
BLUR=2.5 DIM=0.82
out="$HOME/.cache/hyprlock"; mkdir -p "$out"
# one at a time, so quick wallpaper changes always end on the newest image
exec 9>"$out/lock"; flock 9
src=$(realpath "$HOME/.config/hypr/wallpapers/current")
size=$(hyprctl monitors -j 2>/dev/null | jq -r 'max_by(.width*.height)|"\(.width)x\(.height)"' 2>/dev/null || true)
[[ $size =~ ^[0-9]+x[0-9]+$ ]] || size=1920x1080
key="$src $(stat -c %Y "$src") $size $BLUR $DIM"
[[ -f $out/bg.png && $(cat "$out/key" 2>/dev/null) == "$key" ]] && exit 0
tmp=$(mktemp "$out/bg.XXXXXX")
trap 'rm -f "$tmp"' EXIT
magick "$src" -resize "$size^" -gravity center -extent "$size" -filter Gaussian \
  -resize 25% -blur "0x$BLUR" -resize "$size!" \
  -evaluate multiply "$DIM" -depth 8 "png:$tmp"
mv "$tmp" "$out/bg.png"; printf '%s' "$key" > "$out/key"
