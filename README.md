# OPO v4.0 & RedComm XG+ Real-World Software Stack (v0.1.0)

Zero-bloat, pure Python stdlib-first software stack turning OPO v4.0 & RedComm XG+ blueprints into runnable, tested code across **Linux**, **macOS**, **Windows**, and **Termux on Android (ARM64)**.

## What's Included in v0.1.0
- **`redcomm_xgplus_failover.py`** — RedComm XG+ `SCION + NTN + MPQUIC` multipath failover core & deterministic fault-injection simulator daemon (`ACTIVE`, `DEGRADED`, `FAILOVER`, `RECOVERING`, `ISOLATED` state machine with MAC/expiry/MTU validation, hysteresis hold, and MPQUIC redundant striping).
- **`opo_cli.py`** — Cross-platform interactive **`opo` CLI Terminal & REPL Shell** with live status bar, terminal-width adaptation, ANSI/VT100 fallback, command discovery (`help`, `status`, `failover`, `benchmarks`, `qkd`, `bft`, `kvcache`, `history`, `exit`), and `--json` structured output.
- **`test_redcomm_xgplus_failover.py` & `test_opo_cli.py`** — 19 automated unit, integration, and CLI tests.
- **Packaging & Launchers:** `pyproject.toml` (`console_scripts = opo`), `Dockerfile`, `install_linux_mac.sh`, `install_termux.sh`, `install_windows.ps1`, `opo.cmd`.
- **Roadmap:** `SOFTWARE_ROADMAP_AND_CHANGELOG.md` (live versioned progression `v0.1 -> v0.2 -> ...`).

## One-Liner Remote Install Commands (GitHub)

> **Repo note:** The commands below target `https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/...`. If you publish these files to a dedicated repository (for example `opo-cli`), replace `opo-v4-redcomm-xgplus` with your new repo name (e.g., `https://raw.githubusercontent.com/X3DevBlake/<repo-name>/main/...`).

### 1. Linux & macOS
```bash
curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/install_linux_mac.sh | sh
```

### 2. Termux on Android (ARM64 — Zero Native Compilers Needed)
```bash
curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/install_termux.sh | bash
```

### 3. Windows (PowerShell)
```powershell
irm https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/install_windows.ps1 | iex
```

### 4. Windows (Command Prompt / `cmd.exe`)
```cmd
curl -fsSL https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/opo.cmd -o opo.cmd && opo.cmd status
```

## Local Launch Commands (After Cloning or Extracting the Zip)

### Linux & macOS
```bash
sh ./install_linux_mac.sh
opo                        # Interactive REPL terminal
opo benchmarks             # One-shot benchmark summary
opo --json failover        # Structured JSON telemetry
```

### Termux on Android (ARM64)
```bash
bash ./install_termux.sh
opo                        # Interactive REPL terminal
opo --json status          # Verify Termux platform detection & modules
```

### Windows (PowerShell / CMD)
```powershell
powershell -ExecutionPolicy Bypass -File .\install_windows.ps1
opo                        # Interactive REPL terminal (or .\opo.cmd)
.\opo.cmd --json benchmarks
```

### Standard Python Package Install (Any Platform)
```bash
pip install --no-build-isolation -e .
opo
```

## Running Automated Tests
```bash
python3 -m unittest discover -v -p "test_*.py"
```
