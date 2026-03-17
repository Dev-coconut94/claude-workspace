$startDate  = [datetime]"2025-12-22"
$endDate    = [datetime]"2026-03-17 23:59:59"
$startInt   = 20251222
$endInt     = 20260317

# ── 1. Registry: apps in date range ──────────────────────────────────────────
$regPaths = @(
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
)

$regApps = Get-ItemProperty $regPaths -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -and $_.InstallDate -match '^\d{8}$' } |
    Where-Object { [int]$_.InstallDate -ge $startInt -and [int]$_.InstallDate -le $endInt } |
    Sort-Object InstallDate

# ── 2. Classify each app ──────────────────────────────────────────────────────
$results = foreach ($app in $regApps) {
    $name      = $app.DisplayName
    $instDir   = $app.InstallLocation
    $ver       = $app.DisplayVersion

    # --- 판정 방법 우선순위 ---
    $verdict = $null
    $reason  = $null

    # [방법 1] 잘 알려진 자동 업데이트 앱 패턴 (가장 신뢰도 높음)
    if ($name -match 'Visual C\+\+|Redistributable|Runtime|WebView2|Teams Meeting Add-in|Chrome Remote Desktop') {
        $verdict = "Update"
        $reason  = "Known auto-update component"
    }
    elseif ($name -match '^Microsoft Edge$|^Google Chrome$|^Microsoft Edge WebView') {
        $verdict = "Update"
        $reason  = "Browser auto-update"
    }

    # [방법 2] InstallLocation 폴더 생성일 확인
    if (-not $verdict -and $instDir -and (Test-Path $instDir)) {
        $dirCreated = (Get-Item $instDir -ErrorAction SilentlyContinue).CreationTime
        if ($dirCreated -and $dirCreated -lt $startDate) {
            $verdict = "Update"
            $reason  = "Install folder existed before period (created: $($dirCreated.ToString('yyyy-MM-dd')))"
        } elseif ($dirCreated -and $dirCreated -ge $startDate) {
            $verdict = "New Install"
            $reason  = "Install folder created in period (created: $($dirCreated.ToString('yyyy-MM-dd')))"
        }
    }

    # [방법 3] Program Files 경로 이름으로 폴더 탐색
    if (-not $verdict) {
        $searchName = $name -replace '\s*\(.*\)', '' -replace '\s+\d[\d.]*$', '' -replace '[^\w\s]', ''
        $searchName = $searchName.Trim()
        $pfPaths = @(
            "C:\Program Files\$searchName",
            "C:\Program Files (x86)\$searchName",
            "$env:LOCALAPPDATA\$searchName",
            "$env:APPDATA\$searchName"
        )
        foreach ($p in $pfPaths) {
            if (Test-Path $p) {
                $dirCreated = (Get-Item $p -ErrorAction SilentlyContinue).CreationTime
                if ($dirCreated -and $dirCreated -lt $startDate) {
                    $verdict = "Update"
                    $reason  = "App folder pre-existed: $p (created: $($dirCreated.ToString('yyyy-MM-dd')))"
                } elseif ($dirCreated -and $dirCreated -ge $startDate) {
                    $verdict = "New Install"
                    $reason  = "App folder new: $p (created: $($dirCreated.ToString('yyyy-MM-dd')))"
                }
                break
            }
        }
    }

    # [방법 4] 그래도 모르면 이름 기반 최종 추정
    if (-not $verdict) {
        $verdict = "New Install"
        $reason  = "No prior evidence found (estimated)"
    }

    [PSCustomObject]@{
        Date      = $app.InstallDate
        Verdict   = $verdict
        Reason    = $reason
        Name      = $name
        Version   = $ver
        Publisher = $app.Publisher
    }
}

# ── 3. 신규 설치만 출력 ──────────────────────────────────────────────────────
$newInstalls = $results | Where-Object { $_.Verdict -eq "New Install" }
$updates     = $results | Where-Object { $_.Verdict -eq "Update" }

Write-Host ""
Write-Host "======================================================"
$nNew2 = $newInstalls.Count
Write-Host " [New Install] $nNew2  (2025-12-22 ~ 2026-03-17)"
Write-Host "======================================================"
$newInstalls | Format-Table Date, Name, Version, Publisher -AutoSize

Write-Host ""
Write-Host "======================================================"
$nUpd2 = $updates.Count
Write-Host " [Updates - excluded] $nUpd2"
Write-Host "======================================================"
$updates | Format-Table Date, Name, Version, Reason -AutoSize

Write-Host ""
Write-Host "------------------------------------------------------"
$total = $results.Count
$nNew  = $newInstalls.Count
$nUpd  = $updates.Count
Write-Host "Total: $total  |  New Install: $nNew  |  Updates excluded: $nUpd"
Write-Host "------------------------------------------------------"
