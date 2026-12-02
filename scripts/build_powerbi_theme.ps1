# Builds powerbi/theme/airlens-theme.json (Living Haze, CLAUDE.md section 4) entirely through the pbir CLI.
# pbir authors themes inside a report, so this creates a throwaway report in $env:TEMP, applies a base
# template, sets colours, fonts and container formatting, validates, then exports the theme JSON.
# Usage (repo root):  powershell -ExecutionPolicy Bypass -File scripts\build_powerbi_theme.ps1 [-Template Custom]
param(
    [string]$Template = "Custom",
    [string]$Pbir = "$env:APPDATA\Python\Python312\Scripts\pbir.exe"
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$out = Join-Path $repo "powerbi\theme\airlens-theme.json"
$work = Join-Path $env:TEMP ("airlens-theme-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force $work | Out-Null
$r = "ThemeScratch.Report"

function Invoke-Pbir {
    # pbir prints warnings on stderr; PowerShell 5.1 would turn those into terminating errors under
    # ErrorActionPreference=Stop, so judge success by the exit code only.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { $log = & $Pbir @args 2>&1 | Out-String } finally { $ErrorActionPreference = $prev }
    if ($LASTEXITCODE -ne 0) { throw "pbir $($args -join ' ') failed:`n$log" }
}

Push-Location $work
try {
    Invoke-Pbir new report $r --thick --no-title
    Invoke-Pbir theme apply-template $r $Template

    # Living Haze tokens: dark canvas, monochrome chrome, colour only for AQI meaning.
    $bg = "#0B0D10"; $surface = "#151A21"; $surface2 = "#1B222C"; $border = "#273140"
    $text = "#E9EEF5"; $text2 = "#8A96A8"; $accent = "#40E0FF"
    $data = '[\"#2E9E4F\",\"#9BCB4C\",\"#F2D13A\",\"#F28C28\",\"#E5403A\",\"#8E1B2E\",\"#5A0F1C\",\"#6B7280\",\"#40E0FF\"]'
    Invoke-Pbir theme set-colors $r --data-colors $data `
        --background $surface --background-light $surface2 --background-dark $bg --background-neutral $border `
        --foreground $text --foreground-light $text --foreground-dark $bg `
        --foreground-neutral-light $border --foreground-neutral-dark $text `
        --foreground-neutral-secondary $text2 --foreground-neutral-tertiary $text2 `
        --foreground-selected $accent --foreground-button $bg --table-accent $accent --accent $accent `
        --shape-stroke $border --good "#2E9E4F" --neutral "#6B7280" --bad "#E5403A" `
        --minimum "#2E9E4F" --center "#F2D13A" --maximum "#8E1B2E" --null "#6B7280" `
        --first-level-elements $text --second-level-elements $text2 --third-level-elements $border `
        --fourth-level-elements $surface2 --hyperlink $accent --visited-hyperlink $text2 `
        --map-pushpin $accent --disabled-text "#6B7280"

    # Power BI renders only installed/built-in fonts, so Geist -> Segoe UI and Instrument Serif -> Cambria
    # (Georgia's old-style digits sit unevenly in numbers).
    # Sizes suit the 1280 x 720 pages: titles 12pt and up, labels 9pt and up.
    $fonts = @(
        @("title", "Segoe UI Semibold", 12, $text), @("header", "Segoe UI Semibold", 12, $text),
        @("label", "Segoe UI", 9, $text2), @("boldLabel", "Segoe UI Semibold", 9, $text),
        @("dataTitle", "Segoe UI", 9, $text2), @("callout", "Cambria", 24, $text),
        @("largeTitle", "Cambria", 18, $text), @("largeLabel", "Segoe UI Semibold", 10, $text),
        @("largeLightLabel", "Segoe UI", 10, $text2), @("lightLabel", "Segoe UI", 9, $text2),
        @("semiboldLabel", "Segoe UI Semibold", 9, $text), @("smallDataLabel", "Segoe UI", 9, $text2),
        @("smallLabel", "Segoe UI", 9, $text2), @("smallLightLabel", "Segoe UI", 9, $text2)
    )
    foreach ($f in $fonts) { Invoke-Pbir theme set-fonts $r $f[0] --font-face $f[1] --font-size $f[2] --color $f[3] }

    # Containers: 1px borders instead of shadows, 12px radius, cards on --surface, canvas on --bg.
    $fmt = @(
        @("*.*.dropShadow.show", "false"), @("*.*.border.show", "true"), @("*.*.border.color", $border),
        @("*.*.border.radius", "8"), @("*.*.border.width", "1"), @("*.*.background.show", "true"),
        @("*.*.background.color", $surface), @("*.*.background.transparency", "0"),
        @("*.*.title.fontFamily", "Segoe UI Semibold"), @("*.*.title.fontSize", "12"), @("*.*.subTitle.fontSize", "9"), @("*.*.title.fontColor", $text), @("*.*.subTitle.fontColor", $text2),
        @("page.*.background.color", $bg), @("page.*.background.transparency", "0"),
        @("page.*.outspace.color", $bg), @("page.*.outspace.transparency", "0"),
        # Charts: faint horizontal gridlines only, no axis titles (the visual title names the measure).
        @("*.*.valueAxis.gridlineColor", $border), @("*.*.valueAxis.gridlineStyle", "solid"),
        @("*.*.valueAxis.showAxisTitle", "false"), @("*.*.categoryAxis.showAxisTitle", "false"),
        @("*.*.categoryAxis.gridlineShow", "false"),
        @("cardVisual.*.value.labelDisplayUnits", "1"), @("cardVisual.*.value.fontFamily", "Cambria"),
        @("cardVisual.*.shadowCustom.show", "false"), @("cardVisual.*.glowCustom.show", "false")
    )
    foreach ($s in $fmt) { Invoke-Pbir theme set-formatting $r $s[0] --value $s[1] }

    Invoke-Pbir theme rename $r "AirLens Living Haze"
    Invoke-Pbir theme validate $r
    $json = & $Pbir cat "$r/theme" 2>$null | Out-String
    # pbir cannot set the theme's display name (rename only changes the file), so set that one field here.
    $json = [regex]::new('("name"\s*:\s*)"' + [regex]::Escape($Template) + '"').Replace($json, '$1"AirLens"', 1)
    if (($json | ConvertFrom-Json).name -ne "AirLens") { throw "theme name was not set to AirLens" }
    [System.IO.File]::WriteAllText($out, $json.Trim() + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-Output "Wrote $out (base template: $Template)"
}
finally {
    Pop-Location
    Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
}
