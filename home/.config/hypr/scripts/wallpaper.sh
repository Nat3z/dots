#!/usr/bin/env bash
# Start the awww wallpaper daemon (if needed) and show the current wallpaper.
# Usage: wallpaper.sh [image]   — passing an image makes it the new "current".
set -u
dir="$HOME/.config/hypr/wallpapers"
if [[ $# -ge 1 ]]; then
  ln -sfn "$(realpath "$1")" "$dir/current"
fi
pgrep -x awww-daemon >/dev/null || { awww-daemon --format xrgb & sleep 0.5; }
awww img "$dir/current" --transition-type grow --transition-duration 1
# recolour waybar and the app menu to match
"$HOME/.config/theme/theme.py" &
# refresh the blurred copy used by the lock screen and fade curtain
"$HOME/.config/hypr/scripts/lock-bg.sh" &
