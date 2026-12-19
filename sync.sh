#!/usr/bin/env bash
# Copy the live config from $HOME into this repo (home/). Review with git diff, then commit.
# Only what is listed here is copied; add new dotfiles to the list.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"

paths=(
  .config/hypr .config/waybar .config/launcher .config/wallpapers-app .config/theme
  .config/rofi .config/wofi .config/dunst
  .config/kitty .config/tmux/tmux.conf .config/zsh .config/oh-my-posh .config/starship
  .config/qt5ct .config/qt6ct .config/Kvantum .config/gtk-3.0 .config/xsettingsd .config/fontconfig
  .config/kdeglobals .gtkrc-2.0 .zshenv
  .local/bin/hypr-caffeinate-toggle .local/bin/v
  .local/share/applications/local.wallpapers.desktop
)
# history, backups, caches and generated files stay out (this repo is public)
skip=(
  '*.bak*' '.zsh_history*' '.zcompdump*' '*.zwc' '.p10k.zsh' '__pycache__'
  'wallbash.conf' '.lock' '/.config/theme/colors.css' '/.config/hypr/wallpapers/current'
)

rm -rf home; mkdir home
(cd "$HOME" && rsync -aR "${skip[@]/#/--exclude=}" "${paths[@]}" "$OLDPWD/home/")
# these formats need absolute paths; install.sh puts the real home back
grep -rlIF "$HOME" home | xargs -r sed -i "s|$HOME|@HOME@|g"
git status --short
