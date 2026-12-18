# ============================================================
# Тестовое восстановление последнего дампа f1_db в отдельную БД
# f1_db_restore, сверка количества строк и проверка функций/триггеров.
# Запуск:
#   powershell -ExecutionPolicy Bypass -File C:\pon\scripts\backup\restore_test.ps1
# ============================================================
param(
    [string]$PgBin = $(if ($env:PG_BIN) { $env:PG_BIN } else { "C:\pg\pgsql\bin" }),
    [string]$DbHost = "localhost",
    [int]$Port = 5432,
    [string]$SourceDatabase = "f1_db",
    [string]$TargetDatabase = "f1_db_restore",
    [string]$BackupFile = "",
    [string]$BackupUser = "f1_backup",
    [string]$BackupPassword = $(if ($env:F1_BACKUP_PASSWORD) { $env:F1_BACKUP_PASSWORD } else { "F1_backup_2026!" }),
    [string]$AdminUser = "postgres",
    [string]$AdminPassword = $(if ($env:F1_ADMIN_PASSWORD) { $env:F1_ADMIN_PASSWORD } else { "postgres" }),
    [string]$BackupDir = $(Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "backups"),
    [string]$LogFile = $(Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "docs\logs\restore_test.log")
)

$ErrorActionPreference = "Continue"
$pgRestore = Join-Path $PgBin "pg_restore.exe"
$psql = Join-Path $PgBin "psql.exe"
$runStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

if (-not $BackupFile) {
    $latest = Get-ChildItem -Path $BackupDir -Filter "f1_db_*.dump" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) { throw "Не найден дамп в каталоге $BackupDir" }
    $BackupFile = $latest.FullName
}
if (-not (Test-Path $BackupFile)) { throw "Файл дампа не найден: $BackupFile" }

$size = (Get-Item $BackupFile).Length
$fileName = Split-Path -Leaf $BackupFile
$startedAt = Get-Date
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("=== Тестовое восстановление БД ===")
$lines.Add("Дата запуска: $runStamp")
$lines.Add("Дамп: $BackupFile ($size байт)")
$lines.Add("Целевая БД: $TargetDatabase")
$lines.Add("")

function Invoke-AdminSql([string]$Database, [string]$Sql) {
    $env:PGPASSWORD = $AdminPassword
    $env:PGSSLMODE = "require"
    $env:PGCLIENTENCODING = "UTF8"
    $out = & $psql -X -A -t -P footer=off -h $DbHost -p $Port -U $AdminUser -d $Database -v ON_ERROR_STOP=1 -c $Sql 2>&1
    if ($LASTEXITCODE -ne 0) { throw (($out | Out-String).Trim()) }
    return (($out | Out-String).Trim())
}

$status = "FAILED"
$message = ""
try {
    # 1. Пересоздание целевой БД
    $exists = Invoke-AdminSql "postgres" "SELECT 1 FROM pg_database WHERE datname = '$TargetDatabase';"
    if ($exists -match "1") {
        Invoke-AdminSql "postgres" "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$TargetDatabase' AND pid <> pg_backend_pid();" | Out-Null
        Invoke-AdminSql "postgres" "DROP DATABASE $TargetDatabase;" | Out-Null
    }
    Invoke-AdminSql "postgres" "CREATE DATABASE $TargetDatabase ENCODING 'UTF8' TEMPLATE template0;" | Out-Null
    $lines.Add("[OK] Целевая БД $TargetDatabase создана заново")

    # 2. Восстановление дампа
    $env:PGPASSWORD = $AdminPassword
    $env:PGSSLMODE = "require"
    $restoreStart = Get-Date
    $restoreOut = & $pgRestore -h $DbHost -p $Port -U $AdminUser -d $TargetDatabase --no-owner --no-privileges --exit-on-error $BackupFile 2>&1
    $restoreExit = $LASTEXITCODE
    $restoreMs = [math]::Round(((Get-Date) - $restoreStart).TotalMilliseconds)
    if ($restoreExit -ne 0) { throw ("pg_restore error: " + (($restoreOut | Out-String).Trim())) }
    $lines.Add("[OK] pg_restore выполнен без ошибок (duration_ms=$restoreMs)")

    # 3. Сверка количества строк в таблицах
    $tables = @("apps", "health_checks", "downtime_periods", "users", "roles", "standings", "audit_log")
    $allMatch = $true
    $lines.Add("")
    $lines.Add("Таблица            | f1_db | f1_db_restore | Результат")
    $lines.Add("-------------------+-------+---------------+----------")
    foreach ($t in $tables) {
        $env:PGPASSWORD = $AdminPassword
        $srcCount = (Invoke-AdminSql $SourceDatabase "SELECT count(*) FROM $t;").Trim()
        $dstCount = (Invoke-AdminSql $TargetDatabase "SELECT count(*) FROM $t;").Trim()
        $ok = ($srcCount -eq $dstCount)
        if (-not $ok) { $allMatch = $false }
        $lines.Add(("{0,-18} | {1,5} | {2,13} | {3}" -f $t, $srcCount, $dstCount, $(if ($ok) { "OK" } else { "MISMATCH" })))
    }
    # backup_log: текущая запись о снятом бэкапе добавляется в основную БД уже
    # после формирования дампа, поэтому в восстановленной копии она отсутствует
    $srcBackup = [int](Invoke-AdminSql $SourceDatabase "SELECT count(*) FROM backup_log;").Trim()
    $dstBackup = [int](Invoke-AdminSql $TargetDatabase "SELECT count(*) FROM backup_log;").Trim()
    $backupOk = ($dstBackup -eq ($srcBackup - 1))
    if (-not $backupOk) { $allMatch = $false }
    $lines.Add(("{0,-18} | {1,5} | {2,13} | {3}" -f "backup_log", $srcBackup, $dstBackup, $(if ($backupOk) { "OK (текущий бэкап)" } else { "MISMATCH" })))
    $lines.Add("")

    # 4. Проверка функций, представлений и триггеров в восстановленной БД
    $checkSql = @"
SELECT 'calc_uptime=' || calc_uptime(1, TIMESTAMP '2026-12-15 00:00:00', TIMESTAMP '2026-12-19 00:00:00');
SELECT 'views=' || count(*) FROM pg_views WHERE schemaname = 'public';
SELECT 'triggers=' || count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
 WHERE NOT t.tgisinternal AND c.relnamespace = 'public'::regnamespace;
SELECT 'audit_rows=' || count(*) FROM audit_log;
"@
    $env:PGPASSWORD = $AdminPassword
    $checkOut = & $psql -X -A -t -h $DbHost -p $Port -U $AdminUser -d $TargetDatabase -v ON_ERROR_STOP=1 -c $checkSql 2>&1
    if ($LASTEXITCODE -ne 0) { throw ("Проверка объектов не пройдена: " + (($checkOut | Out-String).Trim())) }
    $lines.Add("Проверка объектов в восстановленной БД:")
    foreach ($row in ($checkOut -split "`r?`n")) { if ($row.Trim()) { $lines.Add("  " + $row.Trim()) } }
    $lines.Add("")

    if ($allMatch) {
        $status = "SUCCESS"
        $message = "Восстановление $fileName в $TargetDatabase и сверка строк: OK"
        $lines.Add("[OK] Сверка данных и объектов пройдена")
    } else {
        $status = "FAILED"
        $message = "Количество строк не совпадает"
        $lines.Add("[FAIL] Обнаружены расхождения")
    }
} catch {
    $status = "FAILED"
    $message = $_.Exception.Message
    $lines.Add("[FAIL] $message")
}

$durationMs = [math]::Round(((Get-Date) - $startedAt).TotalMilliseconds)
$lines.Add("")
$lines.Add("Итог: $status (duration_ms=$durationMs)")

# Журналирование теста восстановления в backup_log основной БД
$safeMessage = ($message -replace "'", "''")
$safeFile = ($fileName -replace "'", "''")
$sql = "CALL sp_log_backup('RESTORE_TEST', '$safeFile', $size, $durationMs, '$status', '$safeMessage');"
$tmpSql = Join-Path $BackupDir ".restore_log.sql"
Set-Content -LiteralPath $tmpSql -Value $sql -Encoding UTF8
$env:PGPASSWORD = $BackupPassword
$env:PGSSLMODE = "require"
$env:PGCLIENTENCODING = "UTF8"
& $psql -X -q -h $DbHost -p $Port -U $BackupUser -d $SourceDatabase -v ON_ERROR_STOP=1 -f $tmpSql 2>&1 | Out-Null
Remove-Item -LiteralPath $tmpSql -Force -ErrorAction SilentlyContinue

$text = $lines -join "`r`n"
Set-Content -LiteralPath $LogFile -Value $text -Encoding UTF8
Write-Output $text
if ($status -ne "SUCCESS") { exit 1 }
exit 0
