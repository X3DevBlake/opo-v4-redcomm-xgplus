#!/usr/bin/env sh
# OPO v4.0 & Omni Zero-Bloat Installer for Termux on Android (ARM64)
# Strict POSIX sh syntax (works cleanly under both `sh ./install_termux.sh` and `bash ./install_termux.sh`)
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"
ARCH="$(uname -m 2>/dev/null || printf 'unknown')"

if [ -z "${NO_COLOR:-}" ]; then
  C_RESET="\033[0m"
  C_CYAN="\033[38;2;55;210;255m"
  C_BLUE="\033[38;2;115;165;255m"
  C_GREEN="\033[92m"
  C_AMBER="\033[38;2;245;180;65m"
  C_VIOLET="\033[38;2;180;110;235m"
  C_DIM="\033[38;2;140;150;170m"
else
  C_RESET=""
  C_CYAN=""
  C_BLUE=""
  C_GREEN=""
  C_AMBER=""
  C_VIOLET=""
  C_DIM=""
fi

printf "\n"
printf "  %b▄▄▄▄  ▄▄▄▄  ▄▄▄▄ %b    %bOPO Termux%b\n" "${C_AMBER}" "${C_RESET}" "${C_CYAN}" "${C_RESET}"
printf "  %b█  █  █  █  █  █ %b    %bStandalone Installer%b\n" "${C_VIOLET}" "${C_RESET}" "${C_DIM}" "${C_RESET}"
printf "  %b█  █  █▄▄█  █  █ %b    %bTarget:%b Termux\n" "${C_BLUE}" "${C_RESET}" "${C_DIM}" "${C_RESET}"
printf "  %b▀▀▀▀  █     ▀▀▀▀ %b    %bArch:%b   %s\n" "${C_CYAN}" "${C_RESET}" "${C_DIM}" "${C_RESET}" "${ARCH}"
printf "                       %bStatus:%b %bOnline%b\n" "${C_DIM}" "${C_RESET}" "${C_GREEN}" "${C_RESET}"
printf "%b────────────────────────────────────────────────────%b\n" "${C_DIM}" "${C_RESET}"

printf "%b[OK]%b Environment: termux (%s)\n" "${C_GREEN}" "${C_RESET}" "${ARCH}"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  printf "%b[..]%b Installing Python via Termux pkg...\n" "${C_AMBER}" "${C_RESET}"
  pkg update -y && pkg install -y python
  PYTHON_BIN="python"
fi

printf "%b[..]%b [%b██████████████████████████████%b] 100%%\n" "${C_BLUE}" "${C_RESET}" "${C_GREEN}" "${C_RESET}"

LAUNCHER="${PREFIX_DIR}/bin/opo"
mkdir -p "${PREFIX_DIR}/bin"
cat > "${LAUNCHER}" <<EOF
#!/usr/bin/env sh
exec "${PYTHON_BIN}" "${SCRIPT_DIR}/opo_cli.py" "\$@"
EOF
chmod +x "${LAUNCHER}"

printf "%b[OK]%b Installed 'opo' launcher at %s\n" "${C_GREEN}" "${C_RESET}" "${LAUNCHER}"
printf "     %bopo chat%b        Start Omni chat (Antigravity TUI)\n" "${C_CYAN}" "${C_RESET}"
printf "     %bopo benchmarks%b  Run offline smoke benchmarks\n" "${C_CYAN}" "${C_RESET}"
