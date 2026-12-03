<#
.SYNOPSIS
    Installs File Integrity Hash Checker for the current Windows user (no admin required).

.DESCRIPTION
    1. Dynamically locates pythonw.exe (skipping empty Windows Store aliases).
    2. Resolves the full path to hash_checker.pyw.
    3. Adds the script directory to the User PATH environment variable without duplicates.
    4. Registers a "Check File Hash (SHA/MD5)" Explorer right-click menu entry under HKCU.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install_windows.ps1
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Resolve-PythonwPath {
    $candidates = New-Object System.Collections.Generic.List[string]

    # 1. Check pythonw.exe on PATH
    $pythonwCmds = Get-Command pythonw.exe -All -ErrorAction SilentlyContinue
    foreach ($cmd in $pythonwCmds) {
        if ($cmd.Source) {
            $candidates.Add($cmd.Source)
        }
    }

    # 2. Check sibling pythonw.exe next to any python.exe on PATH
    $pythonCmds = Get-Command python.exe -All -ErrorAction SilentlyContinue
    foreach ($cmd in $pythonCmds) {
        if ($cmd.Source) {
            $sibling = Join-Path (Split-Path -Path $cmd.Source -Parent) "pythonw.exe"
            $candidates.Add($sibling)
        }
    }

    # 3. Check Python Launcher (py.exe) if installed
    $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        try {
            $pyExec = & $pyLauncher.Source -3 -c "import os, sys; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))" 2>$null
            if ($pyExec) {
                $candidates.Add($pyExec.Trim())
            }
        }
        catch {
            # Ignore launcher lookup failures and continue probing
        }
    }

    # 4. Probe common per-user and system Python install directories
    $searchRoots = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python"),
        (Join-Path $env:USERPROFILE "miniconda3"),
        (Join-Path $env:USERPROFILE "anaconda3"),
        "C:\Python313",
        "C:\Python312",
        "C:\Python311",
        "C:\Python310",
        "C:\Python39",
        "C:\Python38"
    )
    foreach ($root in $searchRoots) {
        if (Test-Path -LiteralPath $root) {
            $direct = Join-Path $root "pythonw.exe"
            $candidates.Add($direct)
            Get-ChildItem -LiteralPath $root -Directory -Filter "Python*" -ErrorAction SilentlyContinue |
                Sort-Object Name -Descending |
                ForEach-Object {
                    $candidates.Add((Join-Path $_.FullName "pythonw.exe"))
                }
        }
    }

    # Prefer a real pythonw.exe over WindowsApps store stubs
    $fallbackStoreStub = $null
    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if ([string]::IsNullOrWhiteSpace($candidate)) {
            continue
        }
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            continue
        }
        if ($candidate -like "*\Microsoft\WindowsApps\*") {
            if (-not $fallbackStoreStub) {
                $fallbackStoreStub = $candidate
            }
            continue
        }
        return (Resolve-Path -LiteralPath $candidate).Path
    }

    if ($fallbackStoreStub) {
        return $fallbackStoreStub
    }

    throw "Could not locate pythonw.exe. Please install Python 3.8+ from https://www.python.org/downloads/windows/ and ensure Python is added to PATH."
}

# Resolve script folder (supports both running as a .ps1 file and copy-pasting into PowerShell)
$ScriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$ScriptDir = (Resolve-Path -LiteralPath $ScriptDir).Path.TrimEnd("\")
$ScriptPath = Join-Path $ScriptDir "hash_checker.pyw"

if (-not (Test-Path -LiteralPath $ScriptPath -PathType Leaf)) {
    throw "Could not find 'hash_checker.pyw' in '$ScriptDir'. Run this script from the folder containing hash_checker.pyw."
}

$PythonwPath = Resolve-PythonwPath
Write-Host "Found pythonw.exe : $PythonwPath" -ForegroundColor Cyan
Write-Host "Target script     : $ScriptPath" -ForegroundColor Cyan

# 1. Safely add script folder to User PATH (avoiding duplicate entries)
$CurrentUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
$PathEntries = New-Object System.Collections.Generic.List[string]
$AlreadyInPath = $false

if (-not [string]::IsNullOrWhiteSpace($CurrentUserPath)) {
    foreach ($entry in ($CurrentUserPath -split ";")) {
        $trimmed = $entry.Trim()
        if ([string]::IsNullOrWhiteSpace($trimmed)) {
            continue
        }
        $PathEntries.Add($trimmed)
        if ($trimmed.TrimEnd("\").Equals($ScriptDir, [System.StringComparison]::OrdinalIgnoreCase)) {
            $AlreadyInPath = $true
        }
    }
}

if ($AlreadyInPath) {
    Write-Host "User PATH         : '$ScriptDir' is already present (no change needed)." -ForegroundColor Yellow
}
else {
    $PathEntries.Add($ScriptDir)
    $NewUserPath = $PathEntries -join ";"
    [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")

    # Also update the current PowerShell session PATH
    if (-not (($env:Path -split ";") | Where-Object { $_.Trim().TrimEnd("\") -ieq $ScriptDir })) {
        $env:Path = "$env:Path;$ScriptDir"
    }
    Write-Host "User PATH         : Added '$ScriptDir'." -ForegroundColor Green
}

# 2. Register Windows Explorer context menu under HKCU (uses .NET Registry API so '*' is not expanded as a wildcard)
$ShellSubKey = "Software\Classes\*\shell\CheckFileHash"
$CommandSubKey = "$ShellSubKey\command"
$MenuLabel = "Check File Hash (SHA/MD5)"
$CommandValue = "`"$PythonwPath`" `"$ScriptPath`" `"%1`""

$ShellKey = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($ShellSubKey)
try {
    $ShellKey.SetValue("", $MenuLabel, [Microsoft.Win32.RegistryValueKind]::String)
    $ShellKey.SetValue("Icon", "$PythonwPath,0", [Microsoft.Win32.RegistryValueKind]::String)
}
finally {
    $ShellKey.Close()
}

$CmdKey = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($CommandSubKey)
try {
    $CmdKey.SetValue("", $CommandValue, [Microsoft.Win32.RegistryValueKind]::String)
}
finally {
    $CmdKey.Close()
}

Write-Host "Context menu      : Registered 'HKCU:\$ShellSubKey'." -ForegroundColor Green
Write-Host ""
Write-Host "Installation complete!" -ForegroundColor Green
Write-Host "  - Right-click any file in Windows Explorer -> '$MenuLabel'"
Write-Host "    (On Windows 11, use Shift + Right-click or click 'Show more options'.)"
Write-Host "  - Open a new terminal or press Win + R and run 'hash_checker.pyw'."

# ==============================================================================
# OPTIONAL (Windows 11 Only): Restore the classic full right-click context menu
# ------------------------------------------------------------------------------
# By default, Windows 11 hides classic shell items under "Show more options".
# To show "Check File Hash (SHA/MD5)" directly on normal Right-click without
# holding Shift, uncomment the lines below and run them in PowerShell:
#
# $Win11MenuKey = "Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32"
# $MenuKey = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($Win11MenuKey)
# try {
#     $MenuKey.SetValue("", "", [Microsoft.Win32.RegistryValueKind]::String)
# }
# finally {
#     $MenuKey.Close()
# }
# Stop-Process -Name explorer -Force
# Write-Host "Classic Windows 11 right-click menu enabled and Explorer restarted." -ForegroundColor Cyan
# ==============================================================================
