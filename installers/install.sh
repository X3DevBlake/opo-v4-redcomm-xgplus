#!/usr/bin/env sh
# OPO & Omni Unified One-Line Installer (Android Termux, macOS, Linux)
# POSIX sh compatible — zero sudo required.
#
# Usage (after PRs merge to main):
#   curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/installers/install.sh | sh
#
# Usage (from feature branch before merge):
#   curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/feat/omni-agent-native-apps-cli/installers/install.sh | OPO_REF=feat/omni-agent-native-apps-cli sh
set -eu

REPO_URL="${OPO_REPO_URL:-https://github.com/X3DevBlake/opo-v4-redcomm-xgplus.git}"
REPO_REF="${OPO_REF:-main}"
INSTALL_ROOT="${OPO_HOME:-${HOME}/.opo}"
REPO_DIR="${INSTALL_ROOT}/repo"

detect_os() {
  if [ -n "${TERMUX_VERSION:-}" ] || printf '%s' "${PREFIX:-}" | grep -q "com.termux"; then
    printf "android_termux"
  else
    case "$(uname -s 2>/dev/null || printf unknown)" in
      Darwin*) printf "macos" ;;
      Linux*)  printf "linux" ;;
      *)       printf "posix" ;;
    esac
  fi
}

TARGET_OS="$(detect_os)"
printf "[OPO/Omni] Detected platform: %s\n" "${TARGET_OS}"

if [ "${TARGET_OS}" = "android_termux" ]; then
  BIN_DIR="${PREFIX:-/data/data/com.termux/files/usr}/bin"
  if ! command -v git >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1; then
    printf "[OPO/Omni] Installing git & python via Termux pkg...\n"
    pkg update -y && pkg install -y git python
  fi
else
  BIN_DIR="${HOME}/.local/bin"
fi

if ! command -v python3 >/dev/null 2>&1; then
  printf "Error: python3 (>=3.10) is required.\n" >&2
  exit 1
fi
if ! command -v git >/dev/null 2>&1; then
  printf "Error: git is required.\n" >&2
  exit 1
fi

mkdir -p "${INSTALL_ROOT}" "${BIN_DIR}"
if [ -d "${REPO_DIR}/.git" ]; then
  printf "[OPO/Omni] Updating existing install in %s (%s)...\n" "${REPO_DIR}" "${REPO_REF}"
  git -C "${REPO_DIR}" fetch --depth=1 origin "${REPO_REF}"
  git -C "${REPO_DIR}" checkout -f FETCH_HEAD
else
  printf "[OPO/Omni] Cloning %s (%s)...\n" "${REPO_URL}" "${REPO_REF}"
  git clone --depth=1 --branch "${REPO_REF}" "${REPO_URL}" "${REPO_DIR}"
fi

cat > "${BIN_DIR}/opo" <<EOF
#!/usr/bin/env sh
exec python3 "${REPO_DIR}/opo_cli.py" "\$@"
EOF
chmod +x "${BIN_DIR}/opo"

cat > "${BIN_DIR}/omni" <<EOF
#!/usr/bin/env sh
exec python3 "${REPO_DIR}/opo_cli.py" chat "\$@"
EOF
chmod +x "${BIN_DIR}/omni"

cat > "${BIN_DIR}/omni-daemon" <<EOF
#!/usr/bin/env sh
exec python3 "${REPO_DIR}/omni_runtime/daemon.py" "\$@"
EOF
chmod +x "${BIN_DIR}/omni-daemon"

printf "\n[OK] Installed launchers in %s:\n" "${BIN_DIR}"
printf "  opo          -> OPO v4.0 CLI shell\n"
printf "  omni         -> Omni Agent chat\n"
printf "  omni-daemon  -> Local 127.0.0.1 Computer Use & Connector daemon\n"
if [ "${TARGET_OS}" != "android_termux" ]; then
  printf "\nIf '%s' is not yet in PATH, add:\n  export PATH=\"%s:\$PATH\"\n" "${BIN_DIR}" "${BIN_DIR}"
fi
