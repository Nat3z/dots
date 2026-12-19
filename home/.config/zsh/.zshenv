# Environment for every zsh (login, interactive, scripts).
typeset -gx XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
typeset -gx XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
typeset -gx XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
typeset -gx XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"

typeset -U path PATH
path=("$HOME/.local/bin" "$HOME/.bun/bin" "$HOME/.opencode/bin" $path)
export BUN_INSTALL="$HOME/.bun"
export EDITOR=code
