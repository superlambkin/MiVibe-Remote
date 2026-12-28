# Stop every MiVibe Remote process (POC_027A).
#
# Three kinds of processes carry the application:
#   * python.exe   - a source run through the virtual environment
#   * MiVibeRemote.exe - the packaged application and its worker processes
#   * pythonw.exe  - the voice worker started without a console
#
# The virtual environment launcher re-executes the base interpreter, so the
# real process carries neither the path nor the name.  The children of a
# matching process are stopped as well.
#
# Run without administrator rights: a process that was started elevated
# cannot be stopped from a normal shell.

param(
  [string] $LogPath = ""
)

$ErrorActionPreference = "Continue"
$lines = @()

function Get-MivibeProcesses {
    $found = @()
    foreach ($name in @('python.exe', 'pythonw.exe', 'MiVibeRemote.exe', 'mivibe_tap.exe')) {
        $found += @(Get-CimInstance Win32_Process -Filter "Name='$name'" -ErrorAction SilentlyContinue)
    }
    return $found
}

function Test-MivibeProcess($process) {
    if ($null -eq $process) { return $false }
    if ($process.Name -eq 'MiVibeRemote.exe') { return $true }
    $command = "$($process.CommandLine) $($process.ExecutablePath)"
    return ($command -like '*MiVibeRemote*')
}

$all = @(Get-MivibeProcesses)
$roots = @($all | Where-Object { Test-MivibeProcess $_ })
$rootIds = @($roots | ForEach-Object { $_.ProcessId })
$children = @(
    $all | Where-Object { $rootIds -contains $_.ParentProcessId -and $rootIds -notcontains $_.ProcessId }
)
$targets = @($roots + $children)

$lines += "found=" + $targets.Count
foreach ($process in $targets) {
    $lines += "kill target pid=" + $process.ProcessId + " name=" + $process.Name
    try {
        Stop-Process -Id $process.ProcessId -Force -ErrorAction Stop
        $lines += "  stopped pid=" + $process.ProcessId
    }
    catch {
        $lines += "  FAILED pid=" + $process.ProcessId + " " + $_.Exception.Message
    }
}

Start-Sleep -Seconds 2
$remaining = @(Get-MivibeProcesses | Where-Object { Test-MivibeProcess $_ })
$lines += "remaining=" + $remaining.Count

# The control port belongs to the running application, so a free port means
# that no copy is left.
$control = Get-NetUDPEndpoint -LocalPort 31690 -ErrorAction SilentlyContinue
if ($control) {
    $lines += "control port 31690 is still taken"
    $lines += "run this script as administrator if that process was started elevated"
}
else {
    $lines += "control port 31690 is free"
}

$listener = Get-NetTCPConnection -LocalPort 47321 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $lines += "port 47321 is still taken by pid " + $listener.OwningProcess
    $lines += "run this script as administrator if that process was started elevated"
}
else {
    $lines += "port 47321 is free"
}

if ($LogPath) {
    $lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
}
else {
    $lines | ForEach-Object { Write-Output $_ }
}
