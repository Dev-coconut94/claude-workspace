# ============================================================
#  Activity Report: 2025-12-22 ~ 2026-03-17
# ============================================================
$start    = [datetime]"2025-12-22"
$end      = [datetime]"2026-03-17 23:59:59"
$startInt = 20251222
$endInt   = 20260317
$sep      = "=" * 60

function In-Range($dt) {
    return ($dt -ge $start -and $dt -le $end)
}

function Section($title) {
    Write-Host ""
    Write-Host $sep
    Write-Host "  $title"
    Write-Host $sep
}

# ============================================================
# [1] Windows Logon / Account Events (Security Log)
# ============================================================
Section "[1] Windows Logon History (by account)"

try {
    $logons = Get-WinEvent -FilterHashtable @{
        LogName   = "Security"
        Id        = @(4624, 4648)
        StartTime = $start
        EndTime   = $end
    } -ErrorAction SilentlyContinue |
    ForEach-Object {
        $xml  = [xml]$_.ToXml()
        $data = $xml.Event.EventData.Data
        $logonType   = ($data | Where-Object { $_.Name -eq 'LogonType' }).'#text'
        $accountName = ($data | Where-Object { $_.Name -eq 'TargetUserName' }).'#text'
        $domain      = ($data | Where-Object { $_.Name -eq 'TargetDomainName' }).'#text'
        if ($accountName -notmatch '^\$$' -and $accountName -notmatch 'SYSTEM|ANONYMOUS|DWM|UMFD') {
            [PSCustomObject]@{
                Time        = $_.TimeCreated.ToString("yyyy-MM-dd HH:mm")
                EventId     = $_.Id
                Account     = "$domain\$accountName"
                LogonType   = $logonType
            }
        }
    } |
    Group-Object Account |
    ForEach-Object {
        $first = ($_.Group | Sort-Object Time | Select-Object -First 1).Time
        $last  = ($_.Group | Sort-Object Time | Select-Object -Last  1).Time
        [PSCustomObject]@{
            Account    = $_.Name
            Count      = $_.Count
            FirstLogon = $first
            LastLogon  = $last
        }
    } | Sort-Object Count -Descending

    if ($logons) { $logons | Format-Table -AutoSize }
    else { Write-Host "  (no records)" }
} catch { Write-Host "  (need admin rights for Security log)" }


# ============================================================
# [2] Microsoft Store 설치 이력
# ============================================================
Section "[2] Microsoft Store Install/Update"

try {
    $storeEvents = Get-WinEvent -FilterHashtable @{
        LogName   = "Microsoft-Windows-Store/Operational"
        StartTime = $start
        EndTime   = $end
    } -ErrorAction SilentlyContinue |
    Where-Object { $_.Id -in @(8000, 8001, 8002, 8003, 8004, 19) } |
    Select-Object @{N="Time";E={$_.TimeCreated.ToString("yyyy-MM-dd HH:mm")}},
                  Id, Message |
    ForEach-Object {
        $msg = $_.Message -replace '\s+', ' '
        [PSCustomObject]@{
            Time    = $_.Time
            EventId = $_.Id
            Summary = $msg.Substring(0, [Math]::Min(80, $msg.Length))
        }
    }
    if ($storeEvents) { $storeEvents | Format-Table -AutoSize -Wrap }
    else { Write-Host "  (no records or log disabled)" }
} catch { Write-Host "  (log not found)" }

# AppX 설치된 패키지 (설치일 기준)
Write-Host ""
Write-Host "  -- AppX packages installed in period --"
Get-AppxPackage -AllUsers -ErrorAction SilentlyContinue |
    Where-Object { $_.InstallLocation -and (Test-Path $_.InstallLocation) } |
    ForEach-Object {
        $dir = Get-Item $_.InstallLocation -ErrorAction SilentlyContinue
        if ($dir -and (In-Range $dir.CreationTime)) {
            [PSCustomObject]@{
                Date      = $dir.CreationTime.ToString("yyyy-MM-dd")
                Name      = $_.Name
                Version   = $_.Version
                Publisher = $_.Publisher -replace 'CN=', '' -split ',' | Select-Object -First 1
            }
        }
    } | Sort-Object Date | Format-Table -AutoSize


# ============================================================
# [3] Windows 테마 변경 이력
# ============================================================
Section "[3] Theme / Wallpaper Change History"

$themeDir = "$env:LOCALAPPDATA\Microsoft\Windows\Themes"
if (Test-Path $themeDir) {
    Get-ChildItem $themeDir -Filter "*.theme" -ErrorAction SilentlyContinue |
        Where-Object { In-Range $_.LastWriteTime } |
        Select-Object @{N="Date";E={$_.LastWriteTime.ToString("yyyy-MM-dd")}}, Name, @{N="Path";E={$_.FullName}} |
        Format-Table -AutoSize
} else { Write-Host "  (theme directory not found)" }

$curTheme = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes" -ErrorAction SilentlyContinue).CurrentTheme
Write-Host "  Current theme: $curTheme"


# ============================================================
# [4] PowerShell 명령 히스토리
# ============================================================
Section "[4] PowerShell Command History"

$psHistory = "$env:APPDATA\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt"
if (Test-Path $psHistory) {
    $lines = Get-Content $psHistory -ErrorAction SilentlyContinue
    $lineCount = $lines.Count
    Write-Host "  Total $lineCount lines recorded"
    Write-Host ""
    Write-Host "  -- Commands with key keywords --"
    $lines | Where-Object {
        $_ -match 'git |npm |python |node |docker |ssh |curl |wget |gh |az |kubectl'
    } | Select-Object -Last 50 | ForEach-Object { Write-Host "  $_" }
} else {
    Write-Host "  (history file not found)"
}


# ============================================================
# [5] Git 작업 이력 (로컬 레포)
# ============================================================
Section "[5] Git Repository Activity"

$gitRepos = @()
$searchPaths = @("$env:USERPROFILE", "C:\Projects", "C:\Dev", "C:\Work", "C:\src",
                 "$env:USERPROFILE\Documents", "$env:USERPROFILE\Desktop",
                 "E:\", "D:\")

foreach ($sp in $searchPaths) {
    if (Test-Path $sp) {
        Get-ChildItem $sp -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue |
            Where-Object { Test-Path "$($_.FullName)\.git" } |
            ForEach-Object { $gitRepos += $_.FullName }
    }
}

if ($gitRepos.Count -gt 0) {
    foreach ($repo in ($gitRepos | Select-Object -Unique)) {
        Write-Host ""
        Write-Host "  [Repo] $repo"
        $log = git -C "$repo" log --after="2025-12-21" --before="2026-03-18" --oneline --format="%ad %s" --date=short 2>$null
        if ($log) {
            $log | Select-Object -First 20 | ForEach-Object { Write-Host "    $_" }
        } else {
            Write-Host "    (no commits in this period)"
        }
    }
} else {
    Write-Host "  (no Git repos found in search paths)"
}


# ============================================================
# [6] 최근 열었던 파일 (Windows Recent)
# ============================================================
Section "[6] Recently Opened Files"

$recentDir = "$env:APPDATA\Microsoft\Windows\Recent"
if (Test-Path $recentDir) {
    Get-ChildItem $recentDir -File -ErrorAction SilentlyContinue |
        Where-Object { In-Range $_.LastWriteTime } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 30 |
        Select-Object @{N="Date";E={$_.LastWriteTime.ToString("yyyy-MM-dd")}},
                      @{N="File";E={$_.BaseName}} |
        Format-Table -AutoSize
}


# ============================================================
# [7] 브라우저 방문 도메인 (History 파일 파싱)
# ============================================================
Section "[7] Browser - Top Visited Domains"

$browserProfiles = @{
    "Chrome"      = "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\History"
    "Edge"        = "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\History"
    "Brave"       = "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data\Default\History"
    "Naver Whale" = "$env:APPDATA\Naver\Naver Whale\User Data\Default\History"
}

foreach ($browser in $browserProfiles.Keys) {
    $histPath = $browserProfiles[$browser]
    if (-not (Test-Path $histPath)) { continue }

    Write-Host ""
    Write-Host "  [$browser]"

    # SQLite 파일을 temp 에 복사 후 바이너리에서 URL 추출
    $tmp = "$env:TEMP\hist_$browser.db"
    try {
        Copy-Item $histPath $tmp -Force -ErrorAction Stop

        # 바이너리 → 문자열로 URL 패턴 추출
        $bytes   = [System.IO.File]::ReadAllBytes($tmp)
        $text    = [System.Text.Encoding]::UTF8.GetString($bytes)
        $urls    = [regex]::Matches($text, 'https?://[a-zA-Z0-9\-._/?=%&#+:@]{10,200}') |
                   ForEach-Object { $_.Value } |
                   Where-Object { $_ -notmatch 'google\.com/complete|chrome-extension|edge\.microsoft|gstatic|googleapis\.com/generate|accounts\.google\.com/ListAccounts' }

        # 도메인 집계
        $domains = $urls | ForEach-Object {
            try { ([uri]$_).Host } catch { $null }
        } | Where-Object { $_ } |
        Group-Object | Sort-Object Count -Descending | Select-Object -First 20

        $domains | ForEach-Object {
            Write-Host ("    {0,-5} {1}" -f $_.Count, $_.Name)
        }

        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    } catch {
        Write-Host "    (file locked - close the browser and re-run)"
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}


# ============================================================
# [8] Windows 이벤트 요약 (시스템 주요 이벤트)
# ============================================================
Section "[8] System Event Summary"

$lblShutdown = "Shutdown/Restart"
$lblCrash    = "App Crash"
$lblService  = "New Service Registered"

$evtSummary = @(
    @{ Log="System";      Id=@(1074,6006,6008); Label=$lblShutdown },
    @{ Log="Application"; Id=@(1000,1026);       Label=$lblCrash   },
    @{ Log="System";      Id=@(7045);            Label=$lblService  }
)

foreach ($e in $evtSummary) {
    try {
        $evts = Get-WinEvent -FilterHashtable @{
            LogName   = $e.Log
            Id        = $e.Id
            StartTime = $start
            EndTime   = $end
        } -ErrorAction SilentlyContinue | Select-Object -First 10

        $cnt = @($evts).Count
        Write-Host ""
        Write-Host "  [$($e.Label)] $cnt events"
        $evts | ForEach-Object {
            $msg = $_.Message -replace '\s+', ' '
            Write-Host ("    {0}  {1}" -f $_.TimeCreated.ToString("yyyy-MM-dd HH:mm"), $msg.Substring(0,[Math]::Min(70,$msg.Length)))
        }
    } catch { }
}

Write-Host ""
Write-Host $sep
Write-Host "  Report complete"
Write-Host $sep
