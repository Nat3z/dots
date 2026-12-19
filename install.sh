#!/usr/bin/env bash
# Copy home/ into $HOME. Files that would change are first saved to ~/.dots-backup-<time>/.
#   ./install.sh        install
#   ./install.sh -n     only list what would change
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/home"
backup="$HOME/.dots-backup-$(date +%Y%m%d-%H%M%S)"
new=$(mktemp); trap 'rm -f "$new"' EXIT

find . -type f -printf '%P\0' | while IFS= read -r -d '' file; do
  target="$HOME/$file"
  if grep -qIF '@HOME@' "$file"; then sed "s|@HOME@|$HOME|g" "$file" > "$new"; else cp "$file" "$new"; fi
  cmp -s "$new" "$target" && continue
  echo "$file"
  [[ ${1:-} == -n ]] && continue
  if [[ -e $target ]]; then
    mkdir -p "$backup/$(dirname "$file")"; cp -p "$target" "$backup/$file"
  fi
  mkdir -p "$(dirname "$target")"
  cp "$new" "$target"; chmod "$(stat -c %a "$file")" "$target"
done
[[ ${1:-} == -n ]] && exit 0

walls="$HOME/.config/hypr/wallpapers"
[[ -e $walls/current ]] || ln -sfn "$walls/tokyo_below_freezing.png" "$walls/current"
"$HOME/.config/theme/theme.py"   # writes the colours waybar needs to start
[[ ! -d $backup ]] || echo "Replaced files are in $backup"
