# OPO & Omni Unified One-Line Installer for Windows (PowerShell)
# Usage (after PRs merge to main):
#   irm https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/main/installers/install.ps1 | iex
#
# Override branch/ref:
#   $env:OPO_REF = "feat/omni-agent-native-apps-cli"; irm https://raw.githubusercontent.com/X3DevBlake/opo-v4-redcomm-xgplus/feat/omni-agent-native-apps-cli/installers/install.ps1 | iex

$ErrorActionPreference = "Stop"
$RepoUrl = if ($env:OPO_REPO_URL) { $env:OPO_REPO_URL } else { "https://github.com/X3DevBlake/opo-v4-redcomm-xgplus.git" }
$RepoRef = if ($env:OPO_REF) { $env:OPO_REF } else { "main" }
$InstallRoot = if ($env:OPO_HOME) { $env:OPO_HOME } else { Join-Path $env:LOCALAPPDATA "OPO" }
$RepoDir = Join-Path $InstallRoot "repo"
$BinDir = Join-Path $InstallRoot "bin"

$PythonCmd = if (Get-Command py -ErrorAction SilentlyContinue) { "py -3" } elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { throw "Python 3.10+ not found. Install Python from python.org or Microsoft Store." }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Git is required. Install Git for Windows (winget install Git.Git)." }

New-Item -ItemType Directory -Force -Path $InstallRoot, $BinDir | Out-Null

if (Test-Path (Join-Path $RepoDir ".git")) {
    Write-Host "[OPO/Omni] Updating existing install in $RepoDir ($RepoRef)..."
    git -C $RepoDir fetch --depth=1 origin $RepoRef
    git -C $RepoDir checkout -f FETCH_HEAD
} else {
    Write-Host "[OPO/Omni] Cloning $RepoUrl ($RepoRef)..."
    git clone --depth=1 --branch $RepoRef $RepoUrl $RepoDir
}

@"
@echo off
$PythonCmd "$RepoDir\opo_cli.py" %*
"@ | Set-Content -Path (Join-Path $BinDir "opo.cmd") -Encoding ASCII

@"
@echo off
$PythonCmd "$RepoDir\opo_cli.py" chat %*
"@ | Set-Content -Path (Join-Path $BinDir "omni.cmd") -Encoding ASCII

@"
@echo off
$PythonCmd "$RepoDir\omni_runtime\daemon.py" %*
"@ | Set-Content -Path (Join-Path $BinDir "omni-daemon.cmd") -Encoding ASCII

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($UserPath -notlike "*$BinDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$UserPath;$BinDir", "User")
    Write-Host "Added $BinDir to User PATH (restart terminal to activate)."
}

Write-Host "[OK] Installed opo.cmd, omni.cmd, and omni-daemon.cmd in $BinDir"
