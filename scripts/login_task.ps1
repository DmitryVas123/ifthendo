<#
.SYNOPSIS
    Start `ifthendo serve` hidden at every logon, with Task Scheduler (ADR-016).

.DESCRIPTION
    Registers a task for the current user, without administrator rights. It
    runs `pythonw -m ifthendo serve <Scenarios> --log-file data\ifthendo.log`
    in the project folder, so `.env` and `data` are found as on the console.
    Stop the service with `ifthendo stop`; the task's "End" kills it.

.EXAMPLE
    .\scripts\login_task.ps1                 # register, or replace
    .\scripts\login_task.ps1 -WhatIf         # show what would happen
    Start-ScheduledTask -TaskName 'ifthendo serve'   # start now, not at logon
    .\scripts\login_task.ps1 -Remove         # delete the task
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    # Scenario file or folder, relative to the project folder.
    [string]$Scenarios = "data\scenarios",
    [switch]$Remove
)
$ErrorActionPreference = "Stop"
$TaskName = "ifthendo serve"

if ($Remove) {
    if ($PSCmdlet.ShouldProcess($TaskName, "delete the scheduled task")) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        "deleted: $TaskName"
    }
    return
}

$Project = Split-Path -Parent $PSScriptRoot
$Pythonw = Join-Path $Project ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $Pythonw)) {
    throw "not found: $Pythonw. Create the virtual environment first (README)."
}
if (-not (Test-Path (Join-Path $Project $Scenarios))) {
    throw "not found: $Scenarios in $Project"
}
$User = "$env:USERDOMAIN\$env:USERNAME"

$Action = New-ScheduledTaskAction -Execute $Pythonw -WorkingDirectory $Project `
    -Argument "-m ifthendo serve `"$Scenarios`" --log-file data\ifthendo.log"
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $User
$Principal = New-ScheduledTaskPrincipal -UserId $User -LogonType Interactive `
    -RunLevel Limited
# No time limit (the default ends a task after 72 hours), runs on battery,
# restarts after a failure, and never a second copy.
$Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

if ($PSCmdlet.ShouldProcess($TaskName, "register: $Pythonw $($Action.Arguments)")) {
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
        -Principal $Principal -Settings $Settings -Force `
        -Description "ifthendo: schedule and folder scenarios (ADR-016)" | Out-Null
    "registered: $TaskName, starts at your next logon"
    "start it now: Start-ScheduledTask -TaskName '$TaskName'"
    "log: $(Join-Path $Project 'data\ifthendo.log')"
}
