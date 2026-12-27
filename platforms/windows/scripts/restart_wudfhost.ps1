# Restart the WUDFHost instance that hosts the RC003 HID-over-GATT service.
#
# The Frida Gadget stays loaded in that process after the app stops, so its
# hook keeps affecting the Bluetooth GATT path.  Restarting the host gives
# Windows a clean process without the injected Gadget.
#
# Run elevated (admin) - WUDFHost runs as SYSTEM.

param(
  [int] $TargetPid = 0,
  [string] $LogPath = "D:\AI-Agent\MiVibeRemote\platforms\windows\.wudfhost_log.txt"
)

$ErrorActionPreference = "Continue"
$lines = @()

if ($TargetPid -le 0) {
    $lines += "no target pid given"
    $lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
    exit 1
}

try {
    Stop-Process -Id $TargetPid -Force -ErrorAction Stop
    $lines += "killed WUDFHost pid=$TargetPid"
}
catch {
    $lines += "FAILED to kill pid=$TargetPid : " + $_.Exception.Message
}

Start-Sleep -Seconds 3
$alive = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
if ($alive) {
    $lines += "pid=$TargetPid still alive"
}
else {
    $lines += "pid=$TargetPid gone (Windows respawns it on demand)"
}

$lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
