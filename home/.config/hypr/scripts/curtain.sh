#!/usr/bin/env bash
# gtk4-layer-shell has to be loaded before libwayland, hence the preload.
LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so GSK_RENDERER=${GSK_RENDERER:-gl} \
  exec python3 "$(dirname "$(realpath "$0")")/curtain.py" "$@"
