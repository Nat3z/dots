#!/usr/bin/env bash
# Prints a battery glyph + percentage for hyprlock.
bat=/sys/class/power_supply/BAT0
[[ -d $bat ]] || exit 0
cap=$(<"$bat/capacity"); status=$(<"$bat/status")
icons=("󰂎" "󰁺" "󰁻" "󰁼" "󰁽" "󰁾" "󰁿" "󰂀" "󰂁" "󰂂" "󰁹")
icon=${icons[$((cap / 10))]}
[[ $status == Charging ]] && icon="󰂄"
echo "$icon $cap%"
