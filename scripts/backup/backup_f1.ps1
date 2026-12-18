# ============================================================
# Резервное копирование БД f1_db (PostgreSQL 16, pg_dump -Fc)
# Запуск:
#   powershell -ExecutionPolicy Bypass -File C:\pon\scripts\backup\backup_f1.ps1
# Результат: backups/f1_db_YYYYMMDD_HHMMSS.dump + запись в backup_log.
# ============================================================
param(
    [string]$PgBin = $(if ($env:PG_BIN) { $env:PG_BIN } else { "C:\pg\pgsql\bin" }),
    [string]$DbHost = "localhost",
    [int]$Port = 5432,
    [string]$Database = "f1_db",
    [string]$BackupUser = "f1_backup",
    [string]$BackupPassword = $(if ($env:F1_BACKUP_PASSWORD) { $env:F1_BACKUP_PASSWORD } else { "F1_backup_2026!" }),
    [string]$BackupDir = $(Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "backups"),
    [string]$LogFile = $(Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "docs\logs\backup_runs.log")
)

$ErrorActionPreference = "Stop"
$pgDump = Join-Path $PgBin "pg_dump.exe"
$psql = Join-Path $PgBin "psql.exe"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LogFile) | Out-Null

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$fileName = "f1_db_$stamp.dump"
$filePath = Join-Path $BackupDir $fileName
$startedAt = Get-Date
$status = "FAILED"
$message = ""

$env:PGPASSWORD = $BackupPassword
$env:PGSSLMODE = "require"
$env:PGCLIENTENCODING = "UTF8"

try {
    # Сжатый дамп в собственном формате PostgreSQL (Custom format)
    $dumpStart = Get-Date
    $dumpArgs = @(
        "-h", $DbHost, "-p", $Port, "-U", $BackupUser, "-d", $Database,
        "--format=custom", "--compress=6", "--file=$filePath"
    )
    $dumpOutput = & $pgDump @dumpArgs 2>&1
    $dumpExit = $LASTEXITCODE
    $dumpMs = [math]::Round(((Get-Date) - $dumpStart).TotalMilliseconds)
    if ($dumpExit -eq 0 -and (Test-Path $filePath)) {
        $status = "SUCCESS"
        $message = "pg_dump custom format, file=$fileName, duration_ms=$dumpMs"
    } else {
        $status = "FAILED"
        $message = ($dumpOutput | Out-String).Trim()
        if (-not $message) { $message = "pg_dump exit code $dumpExit" }
    }
} catch {
    $status = "FAILED"
    $message = $_.Exception.Message
}

$size = 0
if (Test-Path $filePath) { $size = (Get-Item $filePath).Length }
$durationMs = [math]::Round(((Get-Date) - $startedAt).TotalMilliseconds)

# Журналирование результата через хранимую процедуру sp_log_backup
$safeMessage = ($message -replace "'", "''")
$safeFile = ($fileName -replace "'", "''")
$sql = "CALL sp_log_backup('FULL', '$safeFile', $size, $durationMs, '$status', '$safeMessage');"
$tmpSql = Join-Path $BackupDir ".log_$stamp.sql"
Set-Content -LiteralPath $tmpSql -Value $sql -Encoding UTF8
$logOutput = & $psql -X -q -h $DbHost -p $Port -U $BackupUser -d $Database -v ON_ERROR_STOP=1 -f $tmpSql 2>&1
$logExit = $LASTEXITCODE
Remove-Item -LiteralPath $tmpSql -Force -ErrorAction SilentlyContinue

$line = "{0} | FULL | {1} | {2} bytes | {3} ms | {4} | {5}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $status, $size, $durationMs, $filePath, $message
Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
Write-Output $line
if ($logExit -ne 0) {
    Write-Output ("WARNING: backup_log procedure call failed: " + (($logOutput | Out-String).Trim()))
}
if ($status -ne "SUCCESS") { exit 1 }
exit 0
