# ================================================================
#  OFFBOARDING SCRIPT - Last Day Checklist Runner
#  Run: powershell -ExecutionPolicy Bypass -File offboarding_lastday.ps1
# ================================================================

$sep  = "=" * 62
$sep2 = "-" * 62
$done = @()
$skip = @()

function Header($title) {
    Write-Host ""
    Write-Host $sep
    Write-Host "  $title"
    Write-Host $sep
}

function Ask($prompt) {
    Write-Host ""
    Write-Host "  >> $prompt" -ForegroundColor Yellow
    $ans = Read-Host "     [Y] Run  [S] Skip  [Q] Quit"
    return $ans.ToUpper()
}

function OK($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function INFO($msg) { Write-Host "  [--] $msg" -ForegroundColor Cyan  }
function WARN($msg) { Write-Host "  [!!] $msg" -ForegroundColor Red   }

# ================================================================
Write-Host ""
Write-Host $sep
Write-Host "  OFFBOARDING SCRIPT" -ForegroundColor Cyan
Write-Host "  Run Date: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
Write-Host $sep


# ================================================================
# [1] GitHub CLI logout
# ================================================================
Header "[1] GitHub CLI - Sign out personal account"

$ghPath = "C:\Program Files\GitHub CLI\gh.exe"
if (Test-Path $ghPath) {
    INFO "Checking current login status..."
    & $ghPath auth status 2>&1 | ForEach-Object { Write-Host "       $_" }

    $ans = Ask "Logout GitHub CLI (gh auth logout)"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        & $ghPath auth logout --hostname github.com 2>&1
        OK "GitHub CLI logout complete"
        $done += "GitHub CLI logout"
    } else { $skip += "GitHub CLI logout" }
} else {
    INFO "GitHub CLI not found - skipping"
}


# ================================================================
# [2] Git global credentials
# ================================================================
Header "[2] Git - Remove global user config and credentials"

INFO "Current git config:"
git config --global --get user.name  2>&1 | ForEach-Object { Write-Host "       user.name  = $_" }
git config --global --get user.email 2>&1 | ForEach-Object { Write-Host "       user.email = $_" }

$ans = Ask "Remove git global user.name and user.email"
if ($ans -eq "Q") { exit }
if ($ans -eq "Y") {
    git config --global --unset user.name  2>&1 | Out-Null
    git config --global --unset user.email 2>&1 | Out-Null
    OK "Git global user info removed"
    $done += "Git global config cleared"
} else { $skip += "Git global config" }

$ans = Ask "Remove GitHub entries from Windows Credential Manager"
if ($ans -eq "Q") { exit }
if ($ans -eq "Y") {
    $creds = cmdkey /list 2>&1 | Select-String "github|git"
    if ($creds) {
        $creds | ForEach-Object {
            $target = ($_ -split "=")[1].Trim()
            cmdkey /delete:$target 2>&1 | Out-Null
            OK "Deleted credential: $target"
        }
    } else {
        INFO "No GitHub entries found in Windows Credential Manager"
    }
    $done += "Windows credential manager cleared"
} else { $skip += "Windows credentials" }


# ================================================================
# [3] Git Credential Manager cache
# ================================================================
Header "[3] Git Credential Manager - Clear cache"

$ans = Ask "Clear Git Credential Manager cache"
if ($ans -eq "Q") { exit }
if ($ans -eq "Y") {
    git credential-manager clear 2>&1 | Out-Null
    $gcmDb = "$env:LOCALAPPDATA\GitCredentialManager"
    if (Test-Path $gcmDb) {
        Remove-Item "$gcmDb\*.db" -Force -ErrorAction SilentlyContinue
        OK "GCM database cleared"
    }
    $done += "Git Credential Manager cleared"
} else { $skip += "GCM cache" }


# ================================================================
# [4] Telegram Desktop
# ================================================================
Header "[4] Telegram Desktop - Backup data then uninstall"

$tgData = "$env:APPDATA\Telegram Desktop"
if (Test-Path $tgData) {
    $tgSize = (Get-ChildItem $tgData -Recurse -ErrorAction SilentlyContinue |
               Measure-Object -Property Length -Sum).Sum
    $tgMB   = [math]::Round($tgSize / 1MB, 1)
    INFO "Telegram data size: ${tgMB} MB  (path: $tgData)"

    $ans = Ask "Backup Telegram data to E:\Backup_Telegram"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        New-Item -ItemType Directory -Path "E:\Backup_Telegram" -Force | Out-Null
        Copy-Item $tgData "E:\Backup_Telegram\" -Recurse -Force -ErrorAction SilentlyContinue
        OK "Telegram data backed up -> E:\Backup_Telegram"
        $done += "Telegram data backed up"
    } else { $skip += "Telegram backup" }

    $ans = Ask "Uninstall Telegram Desktop"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        $tgUninstall = (Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -like "*Telegram*" }).UninstallString
        if ($tgUninstall) {
            Start-Process $tgUninstall -Wait
            OK "Telegram uninstall initiated"
        } else {
            WARN "Auto-uninstall failed - remove manually via Control Panel"
        }
        $done += "Telegram uninstall attempted"
    } else { $skip += "Telegram uninstall" }
} else {
    INFO "Telegram data folder not found"
}


# ================================================================
# [5] Brave browser personal data
# ================================================================
Header "[5] Brave Browser - Clear personal profile data"

$ans = Ask "Force-close Brave browser process"
if ($ans -eq "Q") { exit }
if ($ans -eq "Y") {
    Stop-Process -Name "brave" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    OK "Brave closed"
}

$braveProfile = "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data\Default"
if (Test-Path $braveProfile) {
    $ans = Ask "Delete Brave history, cookies, login data"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        $targets = @("History", "History-journal", "Cookies", "Cookies-journal",
                     "Login Data", "Login Data For Account", "Web Data", "Favicons")
        foreach ($t in $targets) {
            $p = "$braveProfile\$t"
            if (Test-Path $p) {
                Remove-Item $p -Force -ErrorAction SilentlyContinue
                OK "Deleted: $t"
            }
        }
        $done += "Brave personal data cleared"
    } else { $skip += "Brave data" }
} else {
    INFO "Brave profile not found"
}


# ================================================================
# [6] PowerShell history
# ================================================================
Header "[6] PowerShell Command History - Backup and clear"

$psHist = "$env:APPDATA\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt"
if (Test-Path $psHist) {
    $lineCount = (Get-Content $psHist).Count
    INFO "Current history: $lineCount lines"

    $ans = Ask "Backup PS history to E:\ps_history_backup.txt then clear"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        Copy-Item $psHist "E:\ps_history_backup.txt" -Force -ErrorAction SilentlyContinue
        Clear-Content $psHist -Force -ErrorAction SilentlyContinue
        OK "History backed up and cleared"
        $done += "PS history cleared"
    } else { $skip += "PS history" }
}


# ================================================================
# [7] WSL SSH keys and personal files
# ================================================================
Header "[7] WSL - Backup SSH keys and personal files"

$wslList = wsl --list --quiet 2>&1
$wslAvailable = $wslList -and ($wslList -notmatch "not installed")

if ($wslAvailable) {
    INFO "Installed WSL distros:"
    $wslList | ForEach-Object { Write-Host "       $_" }

    $ans = Ask "Backup WSL SSH keys to E:\Backup_WSL_SSH"
    if ($ans -eq "Q") { exit }
    if ($ans -eq "Y") {
        New-Item -ItemType Directory -Path "E:\Backup_WSL_SSH" -Force | Out-Null
        wsl cp -r ~/.ssh /mnt/e/Backup_WSL_SSH/ 2>&1 | Out-Null
        OK "WSL SSH keys backed up -> E:\Backup_WSL_SSH"
        $done += "WSL SSH keys backed up"
    } else { $skip += "WSL SSH backup" }

    $ans = Ask "Show WSL home directory listing"
    if ($ans -eq "Y") {
        wsl ls -la ~ 2>&1 | ForEach-Object { Write-Host "       $_" }
    }
} else {
    INFO "WSL not installed or no distros found"
}


# ================================================================
# [8] Personal Git repos - check for unpushed commits
# ================================================================
Header "[8] Personal Git Repos - Check unpushed commits"

$myRepos = @("E:\SAP", "E:\local-ai-workspace", "E:\Codex-App")

foreach ($repo in $myRepos) {
    if (Test-Path "$repo\.git") {
        Write-Host ""
        INFO "Repo: $repo"
        $unpushed = git -C "$repo" log --oneline "@{upstream}..HEAD" 2>$null
        if ($unpushed) {
            WARN "Unpushed commits found:"
            $unpushed | ForEach-Object { Write-Host "       $_" -ForegroundColor Yellow }
        } else {
            OK "All commits pushed"
        }
        $status = git -C "$repo" status --short 2>$null
        if ($status) {
            WARN "Uncommitted changes:"
            $status | ForEach-Object { Write-Host "       $_" -ForegroundColor Yellow }
        }
    }
}


# ================================================================
# [9] Financial security services removal
# ================================================================
Header "[9] Financial Security Services - Remove"

INFO "Detected financial security services (installed 2026-03-11):"
Write-Host "       - AhnLab Safe Transaction"
Write-Host "       - CrossEX Live Checker"
Write-Host "       - INITECH Client Manager"
Write-Host "       - JRSKD24 (JRSign)"
Write-Host ""
INFO "These are installed by banking/brokerage sites."

$ans = Ask "Open Control Panel to remove financial security programs"
if ($ans -eq "Q") { exit }
if ($ans -eq "Y") {
    Start-Process "appwiz.cpl"
    INFO "Control Panel opened - remove financial security programs manually"
    $done += "Control panel opened for financial security apps"
} else { $skip += "Financial security apps" }


# ================================================================
# [10] Final summary
# ================================================================
Header "[DONE] Summary"

Write-Host ""
Write-Host "  Completed:" -ForegroundColor Green
if ($done.Count -gt 0) {
    $done | ForEach-Object { Write-Host "    + $_" -ForegroundColor Green }
} else { Write-Host "    (none)" }

Write-Host ""
Write-Host "  Skipped:" -ForegroundColor Yellow
if ($skip.Count -gt 0) {
    $skip | ForEach-Object { Write-Host "    - $_" -ForegroundColor Yellow }
} else { Write-Host "    (none)" }

Write-Host ""
Write-Host $sep2
Write-Host "  Remaining manual tasks:"
Write-Host "  1. Sign out of Notion / Google Drive / personal cloud accounts"
Write-Host "  2. Remove saved company email passwords from browser"
Write-Host "  3. Check E:\ drive for any remaining personal files"
Write-Host "  4. Return company documents and verify no unauthorized copies"
Write-Host $sep2
Write-Host ""
