#!/usr/bin/env bash
# TINKleBUD installer: puts a `tinklebud` command in ~/.local/bin.
#
#   curl -fsSL https://mjevange.github.io/tinklebud/install.sh | bash
#
# Install and start the wizard right away:
#   curl -fsSL https://mjevange.github.io/tinklebud/install.sh | bash -s -- --run
#
# Run it again any time to update. Works from any shell (bash, zsh, fish).
set -euo pipefail

REPO="${TINKLEBUD_REPO:-https://github.com/mjevange/tinklebud}"
DEST="${TINKLEBUD_HOME:-$HOME/.local/share/tinklebud}"
BIN="$HOME/.local/bin"
LAUNCHER="$BIN/tinklebud"

need() { command -v "$1" >/dev/null 2>&1 || { echo "error: required tool '$1' not found"; exit 1; }; }
need git
need python3
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
  || { echo "error: TINKleBUD needs Python 3.10 or newer"; exit 1; }

echo "Installing TINKleBUD -> $DEST"
if [ -d "$DEST/.git" ]; then
  git -C "$DEST" pull --ff-only --quiet || {
    echo "  existing copy has diverged; re-cloning"
    rm -rf "$DEST"; git clone --depth 1 --quiet "$REPO" "$DEST"
  }
else
  mkdir -p "$(dirname "$DEST")"
  git clone --depth 1 --quiet "$REPO" "$DEST"
fi

mkdir -p "$BIN"
cat > "$LAUNCHER" <<LAUNCH
#!/usr/bin/env bash
PYTHONPATH="$DEST/src" exec python3 -m tinklebud "\$@"
LAUNCH
chmod +x "$LAUNCHER"
echo "Launcher installed -> $LAUNCHER"
echo "Version: $(PYTHONPATH="$DEST/src" python3 -m tinklebud --version)"

if ! case ":$PATH:" in *":$BIN:"*) true;; *) false;; esac; then
  echo
  echo "note: $BIN is not on your PATH. Add it, then open a new shell:"
  echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc"
fi

if [ "${1:-}" = "--run" ]; then
  echo
  { : < /dev/tty; } 2>/dev/null && PYTHONPATH="$DEST/src" exec python3 -m tinklebud < /dev/tty
  PYTHONPATH="$DEST/src" exec python3 -m tinklebud
fi

echo
echo "Done. Start the wizard with:"
echo "  tinklebud            # if ~/.local/bin is on your PATH"
echo "  $LAUNCHER"
