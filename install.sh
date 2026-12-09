#!/usr/bin/env sh
# One-command installer for session-loom (zero runtime dependencies, Python >= 3.10).
set -eu

REPO_URL="https://github.com/lostxiaoq/session-loom.git"

if command -v uv >/dev/null 2>&1; then
  echo "Installing session-loom via uv tool..."
  uv tool install --force "git+${REPO_URL}"
  echo "Done! Run: session-loom doctor && session-loom ui"
  exit 0
fi

if command -v pipx >/dev/null 2>&1; then
  echo "Installing session-loom via pipx..."
  pipx install --force "git+${REPO_URL}"
  echo "Done! Run: session-loom doctor && session-loom ui"
  exit 0
fi

PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  echo "Error: Python 3.10+ is required (or install uv from https://docs.astral.sh/uv/)." >&2
  exit 1
fi

"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"'

INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/session-loom"
BIN_DIR="$HOME/.local/bin"
mkdir -p "$INSTALL_DIR" "$BIN_DIR"

if [ ! -d "$INSTALL_DIR/venv" ]; then
  "$PY" -m venv "$INSTALL_DIR/venv"
fi

"$INSTALL_DIR/venv/bin/pip" install --upgrade --quiet "git+${REPO_URL}"
ln -sf "$INSTALL_DIR/venv/bin/session-loom" "$BIN_DIR/session-loom"
ln -sf "$INSTALL_DIR/venv/bin/sloom" "$BIN_DIR/sloom"

echo "Installed session-loom to $BIN_DIR/session-loom (and alias sloom)."
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Add $BIN_DIR to your PATH, then run: session-loom doctor && session-loom ui" ;;
esac
