$startDate = [datetime]"2025-12-22"
$endDate   = [datetime]"2026-03-17 23:59:59"

# ── 1. Event log: MsiInstaller 1033=Install, 1034=Remove, 1035=Update ──
$events = @{}

try {
    Get-WinEvent -FilterHashtable @{
        LogName   = "Application"
        Id        = @(1033, 1034, 1035)
        StartTime = $startDate
        EndTime   = $endDate
    } -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'MsiInstaller' } |
    ForEach-Object {
        $msg  = $_.Message
        $time = $_.TimeCreated
        $id   = $_.Id
        $name = ""
        if ($msg -match 'Product:\s+(.+?)\s+--') { $name = $Matches[1].Trim() }
        if ($name) {
            $type = switch ($id) {
                1033 { "New Install" }
                1034 { "Remove" }
                1035 { "Update" }
                default { "Install" }
            }
            if (-not $events.ContainsKey($name) -or $events[$name].Time -lt $time) {
                $events[$name] = @{ Type=$type; Time=$time }
            }
        }
    }
} catch { }

# ── 2. Registry: apps installed in date range ──
$regPaths = @(
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
)

$regApps = Get-ItemProperty $regPaths -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -and $_.InstallDate -match '^\d{8}$' } |
    Where-Object { [int]$_.InstallDate -ge 20251222 -and [int]$_.InstallDate -le 20260317 } |
    Sort-Object InstallDate

# ── 3. Merge and classify ──
$confirmed  = [System.Collections.Generic.List[PSCustomObject]]::new()
$estimated  = [System.Collections.Generic.List[PSCustomObject]]::new()

foreach ($app in $regApps) {
    $name       = $app.DisplayName
    $evtType    = $null
    $confidence = "Estimated"

    foreach ($key in $events.Keys) {
        if ($name -like "*$key*" -or $key -like "*$name*") {
            $evtType    = $events[$key].Type
            $confidence = "Confirmed"
            break
        }
    }

    if (-not $evtType) {
        if ($name -match 'Edge|Chrome|WebView2|Teams|Visual C\+\+|Redistributable|Runtime') {
            $evtType = "Update"
        } else {
            $evtType = "New Install"
        }
    }

    $row = [PSCustomObject]@{
        Date      = $app.InstallDate
        Type      = $evtType
        Name      = $name
        Version   = $app.DisplayVersion
        Publisher = $app.Publisher
    }

    if ($confidence -eq "Confirmed") { $confirmed.Add($row) }
    else                             { $estimated.Add($row) }
}

# ── 4. Output ──
Write-Host ""
Write-Host "================================================================"
Write-Host " [A] EVENT LOG CONFIRMED  (Windows Event Log ID 1033/1035 기록)"
Write-Host "================================================================"
if ($confirmed.Count -eq 0) {
    Write-Host " (없음)"
} else {
    $confirmed | Format-Table Date, Type, Name, Version -AutoSize
}

Write-Host ""
Write-Host "================================================================"
Write-Host " [B] ESTIMATED  (Event Log 미기록 -> 앱 이름 패턴으로 추정)"
Write-Host "================================================================"
$estimated | Format-Table Date, Type, Name, Version -AutoSize

$cNew = ($confirmed | Where-Object { $_.Type -eq "New Install" }).Count
$cUpd = ($confirmed | Where-Object { $_.Type -eq "Update" }).Count
$eNew = ($estimated | Where-Object { $_.Type -eq "New Install" }).Count
$eUpd = ($estimated | Where-Object { $_.Type -eq "Update" }).Count

Write-Host ""
Write-Host "----------------------------------------------------------------"
Write-Host ("[A] Confirmed  : Total " + $confirmed.Count + "  (New Install: " + $cNew + " / Update: " + $cUpd + ")")
Write-Host ("[B] Estimated  : Total " + $estimated.Count  + "  (New Install: " + $eNew + " / Update: " + $eUpd + ")")
Write-Host ("    Grand Total: " + ($confirmed.Count + $estimated.Count))
Write-Host "----------------------------------------------------------------"
