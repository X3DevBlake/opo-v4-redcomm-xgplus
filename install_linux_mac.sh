#!/usr/bin/env sh
# OPO v4.0 & RedComm XG+ Portable Installer & Launcher for Linux and macOS (POSIX sh compatible)
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Error: python3 (>=3.9) is required." >&2
  exit 1
fi

BIN_DIR="${HOME}/.local/bin"
mkdir -p "$BIN_DIR"

cat > "${BIN_DIR}/opo" <<EOF
#!/usr/bin/env sh
exec "${PYTHON_BIN}" "${SCRIPT_DIR}/opo_cli.py" "\$@"
EOF
chmod +x "${BIN_DIR}/opo"

echo "Installed portable 'opo' launcher at ${BIN_DIR}/opo"
echo "Ensure ${BIN_DIR} is in your PATH, then run: opo"
