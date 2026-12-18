# ============================================================
# Регистрация задачи планировщика Windows для ежедневного бэкапа.
# Запуск от имени обычного пользователя (задача текущего пользователя):
#   powershell -ExecutionPolicy Bypass -File C:\pon\scripts\backup\register_task.ps1
# ============================================================
param(
    [string]$TaskName = "F1_DB_Backup",
    [string]$StartTime = "02:00",
    [string]$ScriptDir = $PSScriptRoot
)
$cmd = Join-Path $ScriptDir "run_backup.cmd"
if (-not (Test-Path $cmd)) { throw "Не найден $cmd" }
$action = "`"$cmd`""
$out = schtasks.exe /Create /TN $TaskName /SC DAILY /ST $StartTime /TR $action /F 2>&1
$out | Write-Output
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
schtasks.exe /Query /TN $TaskName /V /FO LIST | Write-Output
exit 0
