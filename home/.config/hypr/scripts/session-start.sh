#!/usr/bin/env bash
# First thing Hyprland runs. After an SDDM auto-login nobody has typed a password
# yet, so lock at once. After a normal password login, just fade the desktop in.
dir="$HOME/.config/hypr/scripts"
service=$(loginctl show-session "${XDG_SESSION_ID:-}" -p Service --value 2>/dev/null)
service=${SESSION_START_SERVICE:-$service}   # for testing
# anything other than a known password login gets locked
[[ $service == sddm ]] && exec "$dir/curtain.sh" --login

locked() { [[ $(timeout 1 hyprctl locked 2>/dev/null) == true ]]; }
for _ in 1 2 3; do
  setsid -f "$dir/lock.sh" >/dev/null 2>&1
  for _ in {1..30}; do locked && exit 0; sleep 0.1; done
done
# The lock never came up: end the session, back to SDDM's password screen.
[[ -n ${SESSION_START_DRY:-} ]] && { echo "would end session"; exit 1; }
hyprctl dispatch 'hl.dsp.exit()' >/dev/null 2>&1; sleep 3
loginctl terminate-session "${XDG_SESSION_ID:-self}"
