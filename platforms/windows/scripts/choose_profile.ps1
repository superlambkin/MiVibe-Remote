# Ask which profile the application should load at the start (POC_027A).
#
# The script prints the numbered list of the profiles, reads the number
# from the console and writes the chosen profile id to the standard
# output.  An empty answer keeps the profile that is the default.

param(
  [string] $KeysPath = "$env:APPDATA\MiVibeRemote\xiaomi_keys.json",
  [string] $ConfigPath = "$env:APPDATA\MiVibeRemote\xiaomi.json",
  [string] $OutFile = "",
  [string] $Default = "obsidian"
)

$ErrorActionPreference = "Continue"

# The profiles of the factory, with the name that the window shows.
$names = [ordered]@{
  codex = "Codex"
  workbuddy = "WorkBuddy"
  wechat = "WeChat"
  qianwen = "Qianwen"
  obsidian = "Obsidian"
}

$active = ""
if (Test-Path -LiteralPath $ConfigPath) {
  try {
    $config = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($config.PSObject.Properties.Name -contains "active_preset") {
      $active = [string] $config.active_preset
    }
  }
  catch {
    $active = ""
  }
}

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
  }
  catch {
    # The profiles of the user are a bonus, the factory ones are enough.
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
  if ($entry.Key -eq $Default) { $mark = " *" }
  Write-Host ("   {0}) {1}{2}" -f $index, $entry.Value, $mark)
}
Write-Host ""

# The default is the profile that the start uses when nobody picks one.
$chosen = $Default
if (-not $ids.Contains($Default)) {
  $chosen = $active
}
$label = $names[$chosen]
if (-not $label) { $label = $chosen }

$answer = Read-Host "   number (Enter = $label)"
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
