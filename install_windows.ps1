# OPO v4.0 & RedComm XG+ Portable Installer for Windows (PowerShell)
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonCmd = if (Get-Command py -ErrorAction SilentlyContinue) { "py -3" } elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { throw "Python 3.9+ not found in PATH." }

$BinDir = Join-Path $env:LOCALAPPDATA "OPO\bin"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

$CmdPath = Join-Path $BinDir "opo.cmd"
@"
@echo off
$PythonCmd "$ScriptDir\opo_cli.py" %*
"@ | Set-Content -Path $CmdPath -Encoding ASCII

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($UserPath -notlike "*$BinDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$UserPath;$BinDir", "User")
    Write-Host "Added $BinDir to User PATH (restart terminal to activate)."
}

Write-Host "Installed portable 'opo' launcher at $CmdPath"
Write-Host "Run interactive shell: opo"
