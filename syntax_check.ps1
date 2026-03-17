$errors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile(
    'E:\Cluade Workspace\offboarding_lastday.ps1',
    [ref]$null,
    [ref]$errors
)
if ($errors.Count -eq 0) {
    Write-Host "Syntax OK"
} else {
    $errors | ForEach-Object { Write-Host "ERROR: $_" }
}
