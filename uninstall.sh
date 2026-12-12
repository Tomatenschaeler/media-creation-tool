#!/bin/sh
# Removes the menu entry and the Claude/LM Studio connections; optionally the whole folder.
cd "$(dirname "$0")"
[ -x .venv/bin/python ] && .venv/bin/python mct/cli.py chat-stop >/dev/null 2>&1
[ -x .venv/bin/python ] && .venv/bin/python setup.py --uninstall
L=de; [ -f lang.txt ] && L=$(cat lang.txt)
if [ "$L" = en ]; then Q="Also delete the folder $PWD with all models and created files? [y/N] "; else Q="Auch den Ordner $PWD mit allen Modellen und erstellten Dateien löschen? [j/N] "; fi
printf "%s" "$Q"; read -r A
case "$A" in [jJyY]) D="$PWD"; cd / && rm -rf "$D" ;; esac
