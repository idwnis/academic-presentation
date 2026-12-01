#!/usr/bin/env bash
# Install academic-presentation for every agent found on this machine (symlinks, so updates apply everywhere).
#   bash install.sh          # link into Claude Code, Codex, Gemini CLI, ~/.agents
#   bash install.sh --zip    # also build academic-presentation.zip for claude.ai / Claude desktop upload
#   bash install.sh --deps   # also pip-install the Python packages
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="academic-presentation"

link() {  # $1 = skills folder of an agent
  local dir="$1"
  mkdir -p "$dir"
  if [ -L "$dir/$NAME" ] || [ ! -e "$dir/$NAME" ]; then
    ln -sfn "$SRC" "$dir/$NAME"
    echo "linked  $dir/$NAME"
  else
    echo "skipped $dir/$NAME (a real folder is there; remove it to link)"
  fi
}

[ -d "$HOME/.claude" ] && link "$HOME/.claude/skills"
[ -d "$HOME/.codex" ] && link "$HOME/.codex/skills"
if [ -d "$HOME/.gemini" ]; then
  if [ -d "$HOME/.gemini/config/skills" ]; then link "$HOME/.gemini/config/skills"; else link "$HOME/.gemini/skills"; fi
fi
link "$HOME/.agents/skills"   # shared alias read by Codex, Gemini CLI and Copilot CLI

for arg in "$@"; do
  case "$arg" in
    --zip)
      out="$(dirname "$SRC")/$NAME.zip"
      (cd "$(dirname "$SRC")" && rm -f "$out" && zip -qr "$out" "$NAME" \
        -x "*/__pycache__/*" "*.DS_Store" "*/brand/*" "*/.git/*" "*/.github/*" "*/.gitignore" "*/evals/*" "*/README.md" "*/install.sh")
      echo "zip     $out"
      ;;
    --deps)
      python3 -m pip install --user -r "$SRC/requirements.txt"
      ;;
  esac
done
python3 "$SRC/scripts/doctor.py" || true
