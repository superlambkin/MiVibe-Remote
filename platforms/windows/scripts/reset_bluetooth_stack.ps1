# Reset the Windows Bluetooth stack by disabling and re-enabling the radio.
#
# A stale BLE state makes every GATT service request fail with
# "unresolved services" even though the device is still paired.  Cycling the
# radio forces Windows to rebuild the connection with the remote.
#
# Run elevated (admin).

param(
  [string] $LogPath = "D:\AI-Agent\MiVibeRemote\platforms\windows\.bt_reset_log.txt"
)

$ErrorActionPreference = "Continue"
$lines = @()

$radio = Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue |
    Where-Object { $_.FriendlyName -like "*Radio*" -or $_.InstanceId -like "USB\VID_8087*" } |
    Select-Object -First 1

if ($null -eq $radio) {
    $lines += "Bluetooth radio device not found"
    $lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
    exit 1
}

$lines += "radio=" + $radio.FriendlyName + " instance=" + $radio.InstanceId

try {
    Disable-PnpDevice -InstanceId $radio.InstanceId -Confirm:$false -ErrorAction Stop
    $lines += "disabled"
}
catch {
    $lines += "disable failed: " + $_.Exception.Message
}

Start-Sleep -Seconds 5

try {
    Enable-PnpDevice -InstanceId $radio.InstanceId -Confirm:$false -ErrorAction Stop
    $lines += "enabled"
}
catch {
    $lines += "enable failed: " + $_.Exception.Message
}

Start-Sleep -Seconds 5
$state = Get-PnpDevice -InstanceId $radio.InstanceId -ErrorAction SilentlyContinue
$lines += "final status=" + $state.Status

$lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
