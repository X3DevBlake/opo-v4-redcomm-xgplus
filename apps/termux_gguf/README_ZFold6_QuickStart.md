# Omni on Samsung Galaxy Z Fold 6 Ultra — Quick-Start Guide

Run **`omni-q4_k_m.gguf`** locally and offline on your **Samsung Galaxy Z Fold 6 Ultra (Android ARM64)**.

## Model Verification

- **Folder:** `Omni_GGUF_Exports` (owner-only Restricted)  
- **File:** `omni-q4_k_m.gguf`  
- **Size:** 4.36 GB (4,683,080,704 bytes)  
- **SHA-256 prefix:** `f1020baf3a07...`

---

## Option 1: Fastest (PocketPal AI / ChatterUI — Zero Terminal)

1. Open Google Drive on your phone, navigate to **`Omni_GGUF_Exports`**, and download **`omni-q4_k_m.gguf`** to your phone's **Downloads** folder (`/sdcard/Download/`).  
2. Install **PocketPal AI** (or **ChatterUI**) on Android.  
3. Open the app and tap **Add Model → Local storage**.  
4. Select **`omni-q4_k_m.gguf`** from your **Downloads** folder.  
5. Apply recommended **Galaxy Z Fold 6 Ultra** settings:  
   - **Quantization:** `Q4_K_M`  
   - **Context length:** `4096`  
   - **CPU threads:** `4–6` (start at `6`; drop to `4` if the device warms up during long chats)  
6. Load the model and start chatting offline.

---

## Option 2: Full Omni Stack (Termux \+ `llama-server`)

Use this option if you want a local `llama.cpp` server on `127.0.0.1:8080` and optional integration with `omni_server_v2.py` (`http://localhost:8000`) and `omni_rag_sync.py`.

1. Download both files from **`Omni_GGUF_Exports`** to your phone's **Downloads** folder:  
   - `omni-q4_k_m.gguf`  
   - `setup_omni_zfold6.sh`  
2. Install **Termux** from **F-Droid** (recommended over outdated store builds).  
3. Open Termux and run the one-shot setup script:

```sh
termux-setup-storage && bash ~/storage/downloads/setup_omni_zfold6.sh
```

   The script will:

   

   - Update Termux packages and install `git`, `cmake`, `clang`, `python`, `sqlite`, `curl`, and `wget`.  
   - Symlink `/sdcard/Download/omni-q4_k_m.gguf` into `~/omni/models/omni-q4_k_m.gguf` (avoiding duplicate 4.36 GB storage).  
   - Build `ggml-org/llama.cpp` (`llama-server`) for Android ARM64 (`-DGGML_NATIVE=ON`, CPU-only fallback if Vulkan headers are absent).  
   - Create the launcher script `~/omni/start_omni.sh`.  
4. Start the local inference server:

```sh
~/omni/start_omni.sh
```

   `llama-server` listens on `http://127.0.0.1:8080` with `-t 6 -c 4096`. You can override settings anytime:

```sh
THREADS=4 CTX_SIZE=2048 ~/omni/start_omni.sh
```

5. *(Optional)* If you copy `omni_server_v2.py` (and optionally `omni_rag_sync.py`) into `~/omni`, open a **second Termux session** and run:

```sh
cd ~/omni && python3 omni_rag_sync.py   # optional RAG indexing
cd ~/omni && python3 omni_server_v2.py  # starts on http://localhost:8000
```

