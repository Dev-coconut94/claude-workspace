$apps = Get-ItemProperty `
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -and $_.InstallDate -match '^\d{8}$' } |
    Where-Object { [int]$_.InstallDate -ge 20251222 -and [int]$_.InstallDate -le 20260317 } |
    Select-Object DisplayName, InstallDate, Publisher, DisplayVersion |
    Sort-Object InstallDate

$apps | Format-Table -AutoSize
Write-Host ("총 " + $apps.Count + "개 항목이 2025-12-22 ~ 2026-03-17 기간에 설치되었습니다.")
