# OPO Software Stack v2.02.0

Integrates `OPO_HW_v0.8.92` (`145` BOM lines), `OPO_RSI_v0.67`, and `CAPABILITY_PARITY_ROADMAP_v0.62` (`GPT-6.3 Astra` 272K cliff guard, official MCP Skills Extension `skills/list` & `skills/get`, SHA-256 \+ byte-size \+ origin binding).

## 4-Platform Launch Commands

- Linux / macOS: `bash install_linux_mac.sh && python3 -m opo_sw.opo_cli doctor --hw-v0892 --parity-v062`  
- Termux ARM64: `bash install_termux.sh && python3 -m opo_sw.opo_cli doctor --compact --hw-v0892`  
- Windows PowerShell: `.\install_windows.ps1`  
- Windows CMD: `opo.cmd doctor --hw-v0892 --parity-v062`