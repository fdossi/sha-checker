<#
.SYNOPSIS
    Uninstalls File Integrity Hash Checker Explorer integration and User PATH entry.

.DESCRIPTION
    1. Removes HKCU:\Software\Classes\*\shell\CheckFileHash (no admin required).
    2. Removes the script directory from the User PATH environment variable.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\uninstall_windows.ps1
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Resolve script folder (supports both running as a .ps1 file and copy-pasting into PowerShell)
$ScriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$ScriptDir = (Resolve-Path -LiteralPath $ScriptDir).Path.TrimEnd("\")

# 1. Remove Windows Explorer context menu key under HKCU (uses .NET Registry API so '*' is never expanded as a wildcard)
$ShellSubKey = "Software\Classes\*\shell\CheckFileHash"
$ExistingKey = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($ShellSubKey)

if ($null -ne $ExistingKey) {
    $ExistingKey.Close()
    [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKeyTree($ShellSubKey)
    Write-Host "Context menu      : Removed 'HKCU:\$ShellSubKey'." -ForegroundColor Green
}
else {
    Write-Host "Context menu      : Key 'HKCU:\$ShellSubKey' was not found (already removed)." -ForegroundColor Yellow
}

# 2. Remove script folder from User PATH
$CurrentUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ([string]::IsNullOrWhiteSpace($CurrentUserPath)) {
    Write-Host "User PATH         : User PATH is empty (nothing to remove)." -ForegroundColor Yellow
}
else {
    $RemainingEntries = New-Object System.Collections.Generic.List[string]
    $RemovedCount = 0

    foreach ($entry in ($CurrentUserPath -split ";")) {
        $trimmed = $entry.Trim()
        if ([string]::IsNullOrWhiteSpace($trimmed)) {
            continue
        }
        if ($trimmed.TrimEnd("\").Equals($ScriptDir, [System.StringComparison]::OrdinalIgnoreCase)) {
            $RemovedCount++
            continue
        }
        $RemainingEntries.Add($trimmed)
    }

    if ($RemovedCount -gt 0) {
        $NewUserPath = $RemainingEntries -join ";"
        [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")

        # Also remove from current PowerShell session PATH
        $SessionRemaining = ($env:Path -split ";") | Where-Object {
            -not [string]::IsNullOrWhiteSpace($_) -and
            -not $_.Trim().TrimEnd("\").Equals($ScriptDir, [System.StringComparison]::OrdinalIgnoreCase)
        }
        $env:Path = $SessionRemaining -join ";"

        Write-Host "User PATH         : Removed '$ScriptDir' ($RemovedCount entry removed)." -ForegroundColor Green
    }
    else {
        Write-Host "User PATH         : '$ScriptDir' was not found in User PATH." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Uninstallation complete! Your hash_checker.pyw file itself was not deleted." -ForegroundColor Green

# ==============================================================================
# OPTIONAL (Windows 11 Only): Restore the default compact Windows 11 right-click menu
# ------------------------------------------------------------------------------
# If you previously enabled the classic context menu using the optional snippet
# in install_windows.ps1 and want to revert to Windows 11's default menu,
# uncomment the lines below and run them in PowerShell:
#
# $Win11ClsidKey = "Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}"
# $ExistingMenuKey = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($Win11ClsidKey)
# if ($null -ne $ExistingMenuKey) {
#     $ExistingMenuKey.Close()
#     [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKeyTree($Win11ClsidKey)
#     Stop-Process -Name explorer -Force
#     Write-Host "Restored default Windows 11 context menu and restarted Explorer." -ForegroundColor Cyan
# }
# ==============================================================================
