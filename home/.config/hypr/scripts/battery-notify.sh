#!/usr/bin/env bash
# Small battery watcher: warns at 20% and 10% while discharging, once per drop.
bat=/sys/class/power_supply/BAT0
[[ -d $bat ]] || exit 0
warned=100
while sleep 60; do
  cap=$(<"$bat/capacity"); status=$(<"$bat/status")
  if [[ $status != Discharging ]]; then warned=100; continue; fi
  for level in 20 10 5; do
    if (( cap <= level && warned > level )); then
      urgency=normal; (( level <= 10 )) && urgency=critical
      notify-send -u "$urgency" -i battery-caution "Battery low" "${cap}% remaining"
      warned=$level
    fi
  done
done
