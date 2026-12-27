# Recover the Windows BLE stack for the Xiaomi remote (POC_027A).
#
# Two things can keep the ATVV vendor GATT service unreachable:
#   1. the Windows Bluetooth HID child keeps an exclusive claim on the
#      remote, and the remote then refuses vendor ATT transactions;
#   2. the Bluetooth radio stack itself is in a stale state.
#
# This script releases the HID claim and cycles the radio, then reports the
# final device state.  Run elevated (admin).

param(
  [string] $LogPath = "D:\AI-Agent\MiVibeRemote\platforms\windows\.bt_recover_log.txt"
)

$ErrorActionPreference = "Continue"
$lines = @()

$remote = "E85540F7A27B"

# 1) Release the HID child claim on the remote.
$hidNodes = Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.InstanceId -like "*$remote*" -and $_.Class -eq "HIDClass" }
foreach ($node in $hidNodes) {
    try {
        Disable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false -ErrorAction Stop
        $lines += "hid disabled: " + $node.InstanceId
    }
    catch {
        $lines += "hid disable failed: " + $node.InstanceId + " : " + $_.Exception.Message
    }
}

# 2) Cycle the Bluetooth radio (USB device).
$radio = Get-PnpDevice -Class Bluetooth -EA SilentlyContinue |
    Where-Object { $_.FriendlyName -like "*Radio*" } |
    Select-Object -First 1
if ($null -ne $radio) {
    $lines += "radio=" + $radio.InstanceId
    & pnputil /disable-device $radio.InstanceId 2>&1 | ForEach-Object { $lines += "  " + $_ }
    Start-Sleep -Seconds 5
    & pnputil /enable-device $radio.InstanceId 2>&1 | ForEach-Object { $lines += "  " + $_ }
}
else {
    $lines += "radio not found"
}

Start-Sleep -Seconds 6

Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.InstanceId -like "*$remote*" } |
    ForEach-Object { $lines += "device: " + $_.Status + " " + $_.Class + " " + $_.FriendlyName }

$lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
