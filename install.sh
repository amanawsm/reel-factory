#!/usr/bin/env bash
# Install the skills. Links by default, so git pull updates them; your footage memory stays in your project.
#   ./install.sh claude              -> ~/.claude/skills (all projects)
#   ./install.sh project <dir>       -> <dir>/.claude/skills (one project)
#   ./install.sh antigravity|codex|opencode
#   add --copy to copy instead of link
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE=link; ARGS=()
for a in "$@"; do [ "$a" = "--copy" ] && MODE=copy || ARGS+=("$a"); done
TARGET="${ARGS[0]:-claude}"
install_to() {
  mkdir -p "$1"
  for s in "$REPO"/skills/*/ "$REPO"/skills/reel-factory/bundled/*/; do
    n="$(basename "$s")"; d="$1/$n"
    if [ -e "$d" ] && [ ! -L "$d" ]; then mv "$d" "$d.bak.$(date +%s)"; echo "  backed up old $n"; fi
    rm -f "$d"
    if [ "$MODE" = copy ]; then cp -R "$s" "$d"; else ln -s "${s%/}" "$d"; fi
  done
  echo "✓ reel-factory and footage-library -> $1 ($MODE)"; echo "Next: python3 \"$1/reel-factory/scripts/reel.py\" doctor"
}
git -C "$REPO" config core.hooksPath .githooks 2>/dev/null || true
case "$TARGET" in
  claude)      install_to "$HOME/.claude/skills" ;;
  project)     install_to "${ARGS[1]:-$PWD}/.claude/skills" ;;
  antigravity) install_to "$HOME/.gemini/config/skills" ;;
  codex)       install_to "$HOME/.codex/skills" ;;
  opencode)    install_to "$HOME/.config/opencode/skills" ;;
  *) echo "Usage: ./install.sh [claude|project <dir>|antigravity|codex|opencode] [--copy]"; exit 1 ;;
esac
