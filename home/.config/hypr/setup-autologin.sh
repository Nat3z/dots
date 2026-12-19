#!/usr/bin/env bash
# sudo ~/.config/hypr/setup-autologin.sh          turn auto-login on
# sudo ~/.config/hypr/setup-autologin.sh undo     back to the SDDM login screen
set -euo pipefail
[[ $EUID == 0 ]] || { echo "run with sudo"; exit 1; }
conf=/etc/sddm.conf.d/zz-autologin.conf      # zz: read after the old HyDE files
pam=/etc/pam.d/hyprlock
line='-auth       optional    pam_gnome_keyring.so'
if [[ ${1:-} == undo ]]; then
  rm -f "$conf"; sed -i '/pam_gnome_keyring\.so/d' "$pam"
  echo "Auto-login is off."; exit 0
fi
user=${SUDO_USER:?run with sudo from your own account}
[[ $user != root && -f /usr/share/wayland-sessions/hyprland.desktop ]]
[[ -f $pam.bak-autologin ]] || cp -a "$pam" "$pam.bak-autologin"
# let the password typed into hyprlock unlock the keyring too
grep -q pam_gnome_keyring "$pam" || printf '%s\n' "$line" >> "$pam"
printf '[Autologin]\nUser=%s\nSession=hyprland\nRelogin=false\n' "$user" > "$conf"
chmod 644 "$conf"
echo "Auto-login is on for $user from the next boot."; cat "$conf"; echo "--"; cat "$pam"
