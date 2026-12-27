# Ask which profile the application should load at the start (POC_027A).
#
# The script prints the numbered list of the profiles, reads the number
# from the console and writes the chosen profile id to the standard
# output.  An empty answer keeps the profile that is active now.

param(
  [string] $KeysPath = "$env:APPDATA\MiVibeRemote\xiaomi_keys.json",
  [string] $OutFile = ""
)

$ErrorActionPreference = "Continue"

$names = [ordered]@{}
foreach ($preset in @("codex", "workbuddy", "wechat", "qianwen")) {
  $names[$preset] = $preset
}

$active = ""
if (Test-Path -LiteralPath $KeysPath) {
  try {
    $keys = Get-Content -LiteralPath $KeysPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($keys.custom_presets) {
      foreach ($property in $keys.custom_presets.PSObject.Properties) {
        $label = $property.Value.name
        if (-not $label) { $label = $property.Name }
        $names[$property.Name] = $label
      }
    }
    if ($keys.PSObject.Properties.Name -contains "active_preset") {
      $active = [string] $keys.active_preset
    }
  }
  catch {
    $active = ""
  }
}

if ($names.Count -eq 0) {
  exit 0
}

Write-Host ""
Write-Host "  choose the profile to load:"
$index = 0
$ids = @()
foreach ($entry in $names.GetEnumerator()) {
  $index++
  $ids += $entry.Key
  $mark = ""
  if ($entry.Key -eq $active) { $mark = " *" }
  Write-Host ("   {0}) {1}{2}" -f $index, $entry.Value, $mark)
}
Write-Host ""

$answer = Read-Host "   number (Enter = the one in use)"
$chosen = $active
if (-not [string]::IsNullOrWhiteSpace($answer)) {
  $number = 0
  if ([int]::TryParse($answer.Trim(), [ref] $number)) {
    if ($number -ge 1 -and $number -le $ids.Count) { $chosen = $ids[$number - 1] }
  }
}

if ($OutFile) {
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  [IO.File]::WriteAllText($OutFile, [string] $chosen, $utf8)
}
else {
  Write-Output $chosen
}
