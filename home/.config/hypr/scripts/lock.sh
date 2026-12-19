#!/usr/bin/env bash
# Lock the screen (used by hypridle). hyprlock.conf starts the fade/hover helper.
pidof hyprlock >/dev/null && exit 0
[[ -f $HOME/.cache/hyprlock/bg.png ]] || "$HOME/.config/hypr/scripts/lock-bg.sh"
exec hyprlock
