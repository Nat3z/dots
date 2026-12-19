# dots

Hyprland desktop on Arch: waybar, a custom app menu, and colors that follow the wallpaper.

| Part | Where |
|---|---|
| Hyprland (Lua config), hyprlock, hypridle | `.config/hypr` |
| Bar | `.config/waybar` |
| App menu (Super+Space), GTK4, attached to the bar | `.config/launcher` |
| Wallpaper picker, with a color theme per wallpaper | `.config/wallpapers-app` |
| Theme engine: automatic, presets, or any color | `.config/theme` |
| Other menus: clipboard, emoji, keybinds, power | `.config/rofi` |
| Terminal: kitty, tmux, zsh | `.config/kitty`, `.config/tmux`, `.config/zsh` |
| Qt/GTK theming | `.config/{qt5ct,qt6ct,Kvantum,gtk-3.0,xsettingsd}` |

Neovim has its own repo: [Nat3z/neovim](https://github.com/Nat3z/neovim).

## Install

```sh
yay -S --needed - < packages.txt
./install.sh -n   # list what would change
./install.sh      # replaced files are saved to ~/.dots-backup-<time>/
```

Not included, install separately:

- Fonts: JetBrainsMono Nerd Font and Inter
- [Tela-circle](https://github.com/vinceliuice/Tela-circle-icon-theme) icons (blue), Bibata-Modern-Ice cursor, Catppuccin Mocha GTK theme
- oh-my-zsh with zsh-autosuggestions, zsh-syntax-highlighting and zsh-256color; tmux plugins

The monitor in `hyprland.lua` is set for a 1920x1080@144 laptop screen (`eDP-1`, scale 1.25), so change that first.
`hypr/setup-autologin.sh` is optional and is never run by the installer.

## Update

`./sync.sh` copies the live config into this repo. Check `git diff` before committing: the repo is public.

## Theme

```sh
~/.config/theme/theme.py list
~/.config/theme/theme.py set gruvbox   # for the current wallpaper; also auto or '#ff8800'
```

The wallpapers belong to their original artists.
