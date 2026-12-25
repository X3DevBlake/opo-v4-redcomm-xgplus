# OPO Omni v4 — Cross-Platform Flutter App (`Android · macOS · Windows · Linux`)

Zero-extra-runtime-dependency Material 3 app (uses Dart stdlib `dart:io` + `dart:convert`) connecting safely to `omni_runtime/daemon.py` (`127.0.0.1:8787`, Bearer token, dry-run default).

## Tabs
1. **Chat** — Breathing Gemini neon composer aura, Gemini 4 model selector (`gemini-4-neon`, `gemini-4-carbon`, `gemini-4-hydrogen`, `gemini-4-argon`, `gemma-4-31b-it`, `gemma-4-26b-a4b-it`), effort selector (`low`/`medium`/`high`/`extra`), and mode chips (`Orchestrator`, `Swarm`, `Thinking`, `Persistence`, `ComputerUse`).
2. **Device / CU** — Loopback daemon pairing, binary host probe, normalized `0..1000` Computer Use preview & mandatory live-action confirmation dialog.
3. **Plugins / Antigravity Parity** — Full 13-item Google Antigravity capability matrix with honest runtime tags (`local_ready`, `trust_gated`, `requires_api_key`, `requires_gpu_cluster`).
4. **Train / CLI** — Honest base-training vs QLoRA/DPO/GRPO breakdown and copy-ready Termux / Windows / macOS / Linux CLI one-liners.

## Build Commands
```sh
cd apps/omni_app
flutter pub get
flutter test
flutter build apk --release      # Android
flutter build macos --release    # macOS (run on macOS host)
flutter build windows --release  # Windows (run on Windows host)
flutter build linux --release    # Linux (run on Linux host with GTK3/CMake)
```
Automated matrix builds run via `.github/workflows/build-omni-apps.yml`.

## Network Security
Android `res/xml/network_security_config.xml` permits cleartext HTTP **only** for `127.0.0.1` and `localhost` so loopback daemon pairing works without relaxing HTTPS elsewhere.
