#!/data/data/com.termux/files/usr/bin/env bash
# OPO v4.0 & RedComm XG+ Zero-Bloat Installer for Termux on Android (ARM64)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"

if ! command -v python >/dev/null 2>&1; then
  echo "Installing Python via Termux pkg..."
  pkg update -y && pkg install -y python
fi

LAUNCHER="${PREFIX_DIR}/bin/opo"
cat > "${LAUNCHER}" <<EOF
#!/data/data/com.termux/files/usr/bin/env bash
exec python "${SCRIPT_DIR}/opo_cli.py" "\$@"
EOF
chmod +x "${LAUNCHER}"

echo "Installed zero-bloat 'opo' launcher for Termux at ${LAUNCHER}"
echo "Launch interactive shell: opo"
echo "Run benchmark one-shot:   opo benchmarks"
