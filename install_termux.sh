#!/usr/bin/env sh
# OPO v4.0 & Omni Zero-Bloat Installer for Termux on Android (ARM64)
# Strict POSIX sh syntax (works cleanly under both `sh ./install_termux.sh` and `bash ./install_termux.sh`)
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Installing Python via Termux pkg..."
  pkg update -y && pkg install -y python
  PYTHON_BIN="python"
fi

LAUNCHER="${PREFIX_DIR}/bin/opo"
mkdir -p "${PREFIX_DIR}/bin"
cat > "${LAUNCHER}" <<EOF
#!/usr/bin/env sh
exec "${PYTHON_BIN}" "${SCRIPT_DIR}/opo_cli.py" "\$@"
EOF
chmod +x "${LAUNCHER}"

echo "Installed zero-bloat 'opo' launcher for Termux at ${LAUNCHER}"
echo "Launch interactive shell: opo"
echo "Start Omni chat mode:     opo chat"
echo "Run benchmark one-shot:   opo benchmarks"
