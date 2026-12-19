# Interactive zsh config.

# ── History & options ────────────────────────────────────────────────────────
HISTFILE="$ZDOTDIR/.zsh_history"
HISTSIZE=10000
SAVEHIST=10000
setopt INTERACTIVE_COMMENTS

# ── oh-my-zsh + plugins ──────────────────────────────────────────────────────
export ZSH="$HOME/.oh-my-zsh"
ZSH_THEME="robbyrussell-ascii"
ZSH_AUTOSUGGEST_STRATEGY=(history completion)
plugins=(git sudo zsh-256color zsh-autosuggestions zsh-syntax-highlighting)

# Prompt: oh-my-posh (catppuccin_mocha), as in nat3z/nixos. Until it is
# installed, fall back to the oh-my-zsh theme + starship.
if command -v oh-my-posh >/dev/null; then
    ZSH_THEME=""
elif command -v starship >/dev/null; then
    export STARSHIP_CONFIG="$XDG_CONFIG_HOME/starship/starship.toml"
    export STARSHIP_CACHE="$XDG_CACHE_HOME/starship"
    eval "$(starship init zsh)"
fi
source "$ZSH/oh-my-zsh.sh"
_comp_options+=(globdots)
if command -v oh-my-posh >/dev/null; then
    eval "$(oh-my-posh init zsh --config "$XDG_CONFIG_HOME/oh-my-posh/catppuccin_mocha.omp.json")"
fi

# ── Key bindings, helpers ────────────────────────────────────────────────────
source "$ZDOTDIR/binds.zsh"
for f in "$ZDOTDIR"/{functions,completions}/*.zsh(N); do source "$f"; done

# ── Tools ────────────────────────────────────────────────────────────────────
[[ -s "$HOME/.bun/_bun" ]] && source "$HOME/.bun/_bun"
[[ -r /usr/share/nvm/init-nvm.sh ]] && source /usr/share/nvm/init-nvm.sh
export XDG_DATA_DIRS="$HOME/Desktop:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"

# ── Aliases ──────────────────────────────────────────────────────────────────
alias c='clear' \
    in='yay -S' \
    un='yay -Rns' \
    up='yay -Syu' \
    pl='yay -Qs' \
    pa='yay -Ss' \
    vc='code' \
    fastfetch='fastfetch --logo-type kitty' \
    ..='cd ..' \
    ...='cd ../..' \
    .3='cd ../../..' \
    .4='cd ../../../..' \
    .5='cd ../../../../..' \
    mkdir='mkdir -p'
alias clauded='claude --dangerously-skip-permissions'
alias winboat='env ELECTRON_OZONE_PLATFORM_HINT=x11 GDK_SCALE=1 GDK_DPI_SCALE=1 QT_SCALE_FACTOR=1 /opt/winboat/winboat %U'

# ── From nat3z/nixos ─────────────────────────────────────────────────────────
alias vim='nvim' lg='lazygit' codexd='codex --yolo'
command -v direnv >/dev/null && eval "$(direnv hook zsh)"
# Keep zoxide last.
if command -v zoxide >/dev/null; then
    eval "$(zoxide init zsh)"
    alias cd='z'
fi
