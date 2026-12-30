#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# setup_omni_zfold6.sh
# One-shot Termux setup for running omni-q4_k_m.gguf locally on Android ARM64
# Target device: Samsung Galaxy Z Fold 6 Ultra (Snapdragon 8 Gen 3, ARM64)
#
# Usage:
#   termux-setup-storage && bash ~/storage/downloads/setup_omni_zfold6.sh
# ==============================================================================

set -euo pipefail

OMNI_DIR="${HOME}/omni"
MODELS_DIR="${OMNI_DIR}/models"
LLAMA_DIR="${OMNI_DIR}/llama.cpp"
MODEL_NAME="omni-q4_k_m.gguf"
MODEL_DEST="${MODELS_DIR}/${MODEL_NAME}"
DOWNLOAD_PRIMARY="/sdcard/Download/${MODEL_NAME}"
DOWNLOAD_FALLBACK="${HOME}/storage/downloads/${MODEL_NAME}"
LAUNCHER_PATH="${OMNI_DIR}/start_omni.sh"

# Safe defaults tuned for Snapdragon 8 Gen 3 (ARM64) thermal & RAM headroom
DEFAULT_THREADS=6
DEFAULT_CTX=4096
DEFAULT_HOST="127.0.0.1"
DEFAULT_PORT=8080

log()  { printf '\n[omni-setup] %s\n' "$*"; }
warn() { printf '[omni-setup] WARNING: %s\n' "$*" >&2; }
die()  { printf '[omni-setup] ERROR: %s\n' "$*" >&2; exit 1; }

# ------------------------------------------------------------------------------
# 1. Verify Termux environment & shared storage access
# ------------------------------------------------------------------------------
if [[ -z "${PREFIX:-}" ]] || [[ ! -d "${PREFIX}" ]]; then
    warn "PREFIX is not set; make sure you are running this inside Termux on Android."
fi

log "Checking Android storage access..."
if [[ ! -d "${HOME}/storage/downloads" ]] && [[ ! -r "/sdcard/Download" ]]; then
    if command -v termux-setup-storage >/dev/null 2>&1; then
        log "Requesting storage permission via termux-setup-storage..."
        termux-setup-storage
        sleep 2
    else
        die "Storage access is not configured. Run 'termux-setup-storage', grant permission, and re-run this script."
    fi
fi

# ------------------------------------------------------------------------------
# 2. Update Termux packages & install minimal ARM64 build/runtime dependencies
# ------------------------------------------------------------------------------
log "Updating Termux packages and installing lightweight dependencies..."
if command -v pkg >/dev/null 2>&1; then
    pkg update -y
    pkg upgrade -y -o Dpkg::Options::="--force-confnew"
    pkg install -y git cmake clang python sqlite curl wget
else
    die "'pkg' command not found. Please run this script inside Termux (installed from F-Droid)."
fi

# ------------------------------------------------------------------------------
# 3. Prepare workspace & locate omni-q4_k_m.gguf
# ------------------------------------------------------------------------------
mkdir -p "${MODELS_DIR}"

SOURCE_MODEL=""
if [[ -f "${DOWNLOAD_PRIMARY}" ]]; then
    SOURCE_MODEL="${DOWNLOAD_PRIMARY}"
elif [[ -f "${DOWNLOAD_FALLBACK}" ]]; then
    SOURCE_MODEL="${DOWNLOAD_FALLBACK}"
fi

if [[ -z "${SOURCE_MODEL}" ]]; then
    die "Model file '${MODEL_NAME}' was not found in /sdcard/Download/ or ~/storage/downloads/.
Please download '${MODEL_NAME}' (4.36 GB) from your Google Drive folder 'Omni_GGUF_Exports'
into your phone's Downloads folder first, ensure storage permission is granted
('termux-setup-storage'), and then re-run this script."
fi

log "Linking model file from ${SOURCE_MODEL} -> ${MODEL_DEST}"
if ln -sf "${SOURCE_MODEL}" "${MODEL_DEST}" 2>/dev/null; then
    log "Symlink created (saves 4.36 GB of duplicate storage)."
else
    warn "Symlink failed; copying model file instead (requires ~4.36 GB free space)."
    cp -f "${SOURCE_MODEL}" "${MODEL_DEST}"
fi

# Optional size sanity check (~4.36 GiB / 4,683,080,704 bytes)
MODEL_BYTES=$(wc -c < "${MODEL_DEST}" | tr -d ' ')
if [[ "${MODEL_BYTES}" -lt 4000000000 ]]; then
    warn "Model file appears smaller than expected (${MODEL_BYTES} bytes). Verify your download finished completely."
fi

# ------------------------------------------------------------------------------
# 4. Clone & build ggml-org/llama.cpp (llama-server) for Android ARM64
# ------------------------------------------------------------------------------
if [[ ! -d "${LLAMA_DIR}/.git" ]]; then
    log "Cloning ggml-org/llama.cpp (shallow clone)..."
    git clone --depth 1 https://github.com/ggml-org/llama.cpp.git "${LLAMA_DIR}"
else
    log "Updating existing llama.cpp repository..."
    git -C "${LLAMA_DIR}" pull --ff-only || warn "Could not fast-forward llama.cpp; continuing with existing checkout."
fi

# Detect Vulkan headers; fall back to CPU-only ARM64 NEON build if absent
VULKAN_FLAG="-DGGML_VULKAN=OFF"
if [[ -f "${PREFIX}/include/vulkan/vulkan.h" ]] || [[ -f "/usr/include/vulkan/vulkan.h" ]]; then
    log "Vulkan headers detected; enabling Vulkan backend (-DGGML_VULKAN=ON)."
    VULKAN_FLAG="-DGGML_VULKAN=ON"
else
    log "Vulkan headers not found; using CPU-only ARM64 build (-DGGML_NATIVE=ON, NEON safe)."
fi

BUILD_JOBS="$(nproc 2>/dev/null || echo 4)"
if [[ "${BUILD_JOBS}" -gt 6 ]]; then
    BUILD_JOBS=6
fi

log "Configuring llama-server build with CMake..."
cmake -B "${LLAMA_DIR}/build" -S "${LLAMA_DIR}" \
    -DCMAKE_BUILD_TYPE=Release \
    -DGGML_NATIVE=ON \
    "${VULKAN_FLAG}" \
    -DLLAMA_BUILD_SERVER=ON \
    -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_EXAMPLES=OFF

log "Building llama-server using ${BUILD_JOBS} parallel jobs..."
if ! cmake --build "${LLAMA_DIR}/build" --config Release --target llama-server -j "${BUILD_JOBS}"; then
    if [[ "${VULKAN_FLAG}" == "-DGGML_VULKAN=ON" ]]; then
        warn "Vulkan build failed; retrying with CPU-only fallback (-DGGML_VULKAN=OFF)..."
        rm -rf "${LLAMA_DIR}/build"
        cmake -B "${LLAMA_DIR}/build" -S "${LLAMA_DIR}" \
            -DCMAKE_BUILD_TYPE=Release \
            -DGGML_NATIVE=ON \
            -DGGML_VULKAN=OFF \
            -DLLAMA_BUILD_SERVER=ON \
            -DLLAMA_BUILD_TESTS=OFF \
            -DLLAMA_BUILD_EXAMPLES=OFF
        cmake --build "${LLAMA_DIR}/build" --config Release --target llama-server -j "${BUILD_JOBS}"
    else
        die "llama-server build failed."
    fi
fi

SERVER_BIN="${LLAMA_DIR}/build/bin/llama-server"
[[ -x "${SERVER_BIN}" ]] || die "Expected binary not found at ${SERVER_BIN}"

# ------------------------------------------------------------------------------
# 5. Create ~/omni/start_omni.sh launcher
# ------------------------------------------------------------------------------
log "Creating launcher script at ${LAUNCHER_PATH}..."
cat > "${LAUNCHER_PATH}" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
# ==============================================================================
# start_omni.sh — Launch local llama-server for Omni on Galaxy Z Fold 6 Ultra
# Override defaults with env vars, e.g.:
#   THREADS=4 CTX_SIZE=2048 ./start_omni.sh
# ==============================================================================
set -euo pipefail

OMNI_DIR="\${HOME}/omni"
SERVER_BIN="\${OMNI_DIR}/llama.cpp/build/bin/llama-server"
MODEL_PATH="\${MODEL_PATH:-\${OMNI_DIR}/models/${MODEL_NAME}}"
HOST="\${HOST:-${DEFAULT_HOST}}"
PORT="\${PORT:-${DEFAULT_PORT}}"
THREADS="\${THREADS:-${DEFAULT_THREADS}}"
CTX_SIZE="\${CTX_SIZE:-${DEFAULT_CTX}}"

if [[ ! -x "\${SERVER_BIN}" ]]; then
    echo "ERROR: llama-server not found at \${SERVER_BIN}. Re-run setup_omni_zfold6.sh." >&2
    exit 1
fi

if [[ ! -f "\${MODEL_PATH}" ]]; then
    echo "ERROR: Model file not found at \${MODEL_PATH}." >&2
    echo "Place '${MODEL_NAME}' in /sdcard/Download/ and re-run setup_omni_zfold6.sh." >&2
    exit 1
fi

if [[ -f "\${OMNI_DIR}/omni_server_v2.py" ]]; then
    echo "------------------------------------------------------------------"
    echo "Detected omni_server_v2.py in \${OMNI_DIR}."
    echo "In a second Termux session, start the Omni HTTP bridge on :8000:"
    echo "  cd \${OMNI_DIR} && python3 omni_server_v2.py"
    if [[ -f "\${OMNI_DIR}/omni_rag_sync.py" ]]; then
        echo "Optional RAG indexing before starting:"
        echo "  cd \${OMNI_DIR} && python3 omni_rag_sync.py"
    fi
    echo "------------------------------------------------------------------"
fi

echo "Starting llama-server on http://\${HOST}:\${PORT} (threads=\${THREADS}, ctx=\${CTX_SIZE})..."
exec "\${SERVER_BIN}" \\
    -m "\${MODEL_PATH}" \\
    --host "\${HOST}" \\
    --port "\${PORT}" \\
    -t "\${THREADS}" \\
    -c "\${CTX_SIZE}"
EOF

chmod +x "${LAUNCHER_PATH}"

log "Setup complete!"
printf '\nNext step:\n  %s\n\n' "${LAUNCHER_PATH}"
printf 'Tips for Samsung Galaxy Z Fold 6 Ultra:\n'
printf '  - Default endpoint: http://%s:%s\n' "${DEFAULT_HOST}" "${DEFAULT_PORT}"
printf '  - Lower threads if device warms up: THREADS=4 %s\n' "${LAUNCHER_PATH}"
if [[ -f "${OMNI_DIR}/omni_server_v2.py" ]]; then
    printf '  - To launch omni_server_v2.py (in a second Termux session):\n'
    printf '      cd %s && python3 omni_server_v2.py\n' "${OMNI_DIR}"
fi
