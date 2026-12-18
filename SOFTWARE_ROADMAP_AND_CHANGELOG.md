# OPO v4.0 & RedComm XG+ Software Roadmap & Changelog

## Live Subsystem Progression Matrix

| Subsystem | Current Version | Stage | Next Milestone |
| :--- | :--- | :--- | :--- |
| Interactive `opo` CLI Terminal (4-Platform) | `v0.1.0` | `WORKING_DAEMON` | `v0.2.0`: Wire live `qkd` commands, persistent history file, and tab completion |
| RedComm XG+ `SCION + NTN + MPQUIC` Failover | `v0.1.0` | `WORKING_DAEMON` | `v0.2.0`: Add live UDP/async socket telemetry emitter & multi-AS jitter profiles |
| Hybrid `ML-KEM-1024 + QKD` Session Library | `v0.0.0` | `QUEUED` | `v0.2.0`: Implement HKDF-SHA3-256 combiner, key rotation, and KAT test suite |
| `BFT` Quorum (`T1420`) State Machine | `v0.0.0` | `QUEUED` | `v0.3.0`: Implement 3f+1 quorum engine & Byzantine fault-injection harness |
| Optical `KV-Cache` Fabric Controller | `v0.0.0` | `QUEUED` | `v0.4.0`: Implement wavelength routing table & telemetry HTTP/JSON API |
| `OPO OS` / `OPO-CORE-01` Services & E2E Bench | `v0.0.0` | `QUEUED` | `v0.5.0`: End-to-end subsystem integration & multi-node benchmark runner |

## Changelog

### v0.1.0 (2026-12-17) — Initial Working Scaffold & Failover Core
- **Shipped:**
  - `redcomm_xgplus_failover.py`: SCION path validation (ISD-AS hops, MTU >= 1280, expiry, MAC), 4-medium scoring (Terrestrial Fiber, Subsea OISL, LEO NTN Rel-19, GEO NTN), hysteresis anti-flap failover state machine, MPQUIC redundant striping.
  - `opo_cli.py`: Interactive REPL shell (`opo`) with live status bar, 4-platform detection (`windows`, `linux`, `macos`, `termux`), terminal-width adaptation, ANSI VT100 fallback, and `--json` mode.
  - Cross-platform launchers & manifests: `pyproject.toml`, `Dockerfile`, `install_linux_mac.sh`, `install_termux.sh`, `install_windows.ps1`, `opo.cmd`.
- **Verification:** 19/19 automated unit, integration, and CLI tests passing in VM; deterministic 20-tick failover simulation achieved `p50 = 10.12 ms`, `p99 = 13.00 ms` (< 50 ms budget), `delivery_ratio = 1.0` (20,000/20,000 packets delivered).
- **Open Defects / Backlog for v0.2.0:**
  1. `DEF-SW-001`: Persist `opo` CLI session history to `default_state_dir()/history.log` across restarts.
  2. `DEF-SW-002`: Replace placeholder `qkd` CLI handler with real Hybrid `ML-KEM-1024 + QKD` key-exchange, rotation, and session-security library + Known-Answer Tests (KAT).
  3. `DEF-SW-003`: Add non-blocking asyncio telemetry listener option to `redcomm_xgplus_failover.py` so `opo` can attach to a live local daemon socket.
