#!/usr/bin/env bash
# All rofi menus in one place. Usage: rofi.sh <apps|windows|files|clipboard|clipboard-delete|emoji|keybinds|power>
# Pressing the bind again while a menu is open closes it.
pkill -x rofi && exit 0

launcher="$HOME/.config/rofi/launcher.rasi"
menu="$HOME/.config/rofi/menu.rasi"

case "${1:-apps}" in
  apps)    # ~/.config/launcher; falls back to rofi if it cannot start
    gdbus call --session --dest local.launcher --object-path /local/launcher \
      --method org.gtk.Application.Activate '{}' >/dev/null 2>&1 \
      || "$HOME/.config/launcher/launcher.py" \
      || rofi -show drun -show-icons -theme "$launcher" ;;
  windows) rofi -show window -show-icons -theme "$launcher" ;;
  files)   rofi -show filebrowser -show-icons -theme "$launcher" ;;

  clipboard)
    sel=$(cliphist list | rofi -dmenu -i -p "Clipboard" -display-columns 2 -theme "$menu") || exit 0
    cliphist decode <<<"$sel" | wl-copy ;;
  clipboard-delete)
    sel=$(cliphist list | rofi -dmenu -i -p "Delete" -display-columns 2 -theme "$menu") || exit 0
    cliphist delete <<<"$sel" ;;

  emoji)
    sel=$(rofi -dmenu -i -p "Emoji" -theme "$menu" < "$HOME/.config/rofi/emoji.txt") || exit 0
    printf '%s' "${sel%% *}" | wl-copy
    wtype "${sel%% *}" 2>/dev/null || true ;;

  keybinds)
    hyprctl binds -j | jq -r '.[] | select(.description != "") | .description' \
      | sort -u | rofi -dmenu -i -p "Keybinds" -theme "$menu" >/dev/null ;;

  power)
    choice=$(printf '%s\n' "󰌾  Lock" "󰍃  Log out" "󰤄  Suspend" "󰜉  Reboot" "󰐥  Shut down" \
      | rofi -dmenu -i -p "Power" -theme "$menu" -theme-str 'listview {lines: 5;}') || exit 0
    case "$choice" in
      *Lock)     loginctl lock-session ;;
      *"Log out") hyprctl dispatch 'hl.dsp.exit()' ;;
      *Suspend)  systemctl suspend ;;
      *Reboot)   systemctl reboot ;;
      *"Shut down") systemctl poweroff ;;
    esac ;;

  *) echo "unknown menu: $1" >&2; exit 1 ;;
esac
