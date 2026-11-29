#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_SCRIPT="${SCRIPT_DIR}/agy_bar.py"
EXAMPLE_CONFIG="${SCRIPT_DIR}/config.example.toml"

BIN_DIR="${HOME}/.local/bin"
TARGET_BIN="${BIN_DIR}/agy-bar"
CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/agy-bar"
TARGET_CONFIG="${CONFIG_DIR}/config.toml"

USE_LINK=0
for arg in "$@"; do
  case "$arg" in
    --link)
      USE_LINK=1
      ;;
    -h|--help)
      echo "Usage: ./install.sh [--link]"
      echo "  --link   Symlink ~/.local/bin/agy-bar to this repo's agy_bar.py (dev mode)"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

# Preflight: require Python >= 3.11 (for stdlib tomllib)
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required (version 3.11 or newer)." >&2
  exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  PY_VER="$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
  echo "Error: Python 3.11+ is required (found ${PY_VER})." >&2
  exit 1
fi

# Non-fatal dependency warnings
if ! command -v fuzzel >/dev/null 2>&1; then
  echo "Warning: 'fuzzel' was not found in PATH. Install it via your package manager." >&2
fi

if ! command -v agy >/dev/null 2>&1 && [ ! -x "${HOME}/.local/bin/agy" ]; then
  echo "Warning: 'agy' (Antigravity CLI) was not found in PATH or ~/.local/bin/agy." >&2
fi

# Install executable
mkdir -p "${BIN_DIR}"
if [ "${USE_LINK}" -eq 1 ]; then
  chmod +x "${SRC_SCRIPT}"
  ln -sfn "${SRC_SCRIPT}" "${TARGET_BIN}"
  echo "Linked ${TARGET_BIN} -> ${SRC_SCRIPT}"
else
  install -Dm755 "${SRC_SCRIPT}" "${TARGET_BIN}"
  echo "Installed ${TARGET_BIN}"
fi

# Create initial user config ONLY if it does not already exist
if [ ! -e "${TARGET_CONFIG}" ]; then
  mkdir -p "${CONFIG_DIR}"
  cp "${EXAMPLE_CONFIG}" "${TARGET_CONFIG}"
  echo "Created default config at ${TARGET_CONFIG}"
else
  echo "Preserved existing config at ${TARGET_CONFIG}"
fi

# Helpful PATH hint
case ":${PATH}:" in
  *":${BIN_DIR}:"*) ;;
  *)
    echo "Note: ${BIN_DIR} is not in your PATH. Add it or use the full path in your desktop keybinding."
    ;;
esac

echo "Done! Bind a global shortcut to '${TARGET_BIN}' in your desktop settings."
