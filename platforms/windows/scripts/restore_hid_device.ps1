# Re-enable the Windows Bluetooth HID child for the Xiaomi remote.
#
# recover_bluetooth_stack.ps1 disables it to release the device claim; this
# restores it so the remote works as a keyboard again.
#
# Run elevated (admin).

param(
  [string] $LogPath = "D:\AI-Agent\MiVibeRemote\platforms\windows\.bt_restore_log.txt"
)

$ErrorActionPreference = "Continue"
$lines = @()
$remote = "E85540F7A27B"

$hidNodes = Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.InstanceId -like "*$remote*" -and $_.Class -eq "HIDClass" }
foreach ($node in $hidNodes) {
    try {
        Enable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false -ErrorAction Stop
        $lines += "hid enabled: " + $node.InstanceId
    }
    catch {
        $lines += "hid enable failed: " + $node.InstanceId + " : " + $_.Exception.Message
    }
}

Start-Sleep -Seconds 3

Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.InstanceId -like "*$remote*" } |
    ForEach-Object { $lines += "device: " + $_.Status + " " + $_.Class + " " + $_.FriendlyName }

$lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
