<#
Starts the OEE dashboard with Windows, before anyone logs in. Run as administrator:

    powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1                 # turn on
    powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1 -AllowScreens   # and let the LEDs connect
    powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1 -Remove         # turn off

It runs under your own Windows account without storing your password.
#>
param(
    [switch]$AllowScreens,
    [switch]$Remove,
    [string]$User = "$env:USERDOMAIN\$env:USERNAME"
)
$ErrorActionPreference = 'Stop'
$name = 'OEE dashboard'
$backend = Join-Path (Split-Path $PSScriptRoot) 'backend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$envFile = Join-Path $backend '.env'

$me = New-Object Security.Principal.WindowsPrincipal ([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'Open PowerShell with "Run as administrator" and try again.'
    exit 1
}

if ($Remove) {
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $name
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
    }
    Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    Write-Host 'The dashboard no longer starts with Windows.'
    exit 0
}

if (-not (Test-Path $python) -or -not (Test-Path $envFile)) {
    Write-Host 'Run the setup first. See README.md.'
    exit 1
}

$task = @{
    Action    = New-ScheduledTaskAction -Execute $python -Argument '-m app.cli run' -WorkingDirectory $backend
    Trigger   = New-ScheduledTaskTrigger -AtStartup
    # S4U: runs without anyone logged in, and Windows does not store the password.
    Principal = New-ScheduledTaskPrincipal -UserId $User -LogonType S4U -RunLevel Limited
    Settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
        -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
}
Register-ScheduledTask -TaskName $name @task -Force | Out-Null

if ($AllowScreens) {
    $port = 8000
    $line = Select-String -Path $envFile -Pattern '^OEE_PORT=(\d+)' | Select-Object -First 1
    if ($line) { $port = [int]$line.Matches[0].Groups[1].Value }
    Get-NetFirewallRule -DisplayName $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName $name -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port `
        -Profile Private -RemoteAddress LocalSubnet | Out-Null
    Write-Host "Screens on the same private network can now connect to port $port."
    if (-not (Select-String -Path $envFile -Pattern '^OEE_HOST=0\.0\.0\.0' -Quiet)) {
        Write-Host 'Also change OEE_HOST to 0.0.0.0 in backend\.env, or the screens still cannot connect.'
    }
}

Write-Host 'The dashboard now starts with Windows. Restart the PC to check it, or start it now with:'
Write-Host "    Start-ScheduledTask -TaskName '$name'"
