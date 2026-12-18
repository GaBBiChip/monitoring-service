# ============================================================
# Создание файла MS Access (F1_Monitoring.accdb) с подключением
# к PostgreSQL через ODBC (DSN f1_analyst_dsn, роль f1_analyst).
# Связанные таблицы — представления v_* базы f1_db.
# Запуск (PowerShell 64-bit, установленный драйвер psqlODBC и DSN):
#   powershell -ExecutionPolicy Bypass -File C:\pon\scripts\access\build_access_db.ps1
# ============================================================
param(
    [string]$OutFile = "C:\pon\docs\access\F1_Monitoring.accdb",
    [string]$Dsn = "f1_analyst_dsn",
    [string]$Uid = "f1_analyst",
    [string]$Pwd = "F1_analyst_2026!"
)

$ErrorActionPreference = "Stop"
$connStr = "ODBC;DSN=$Dsn;UID=$Uid;PWD=$Pwd;"
$outDir = Split-Path -Parent $OutFile
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
if (Test-Path $OutFile) { Remove-Item $OutFile -Force }

$engine = New-Object -ComObject DAO.DBEngine.120
$ws = $engine.CreateDatabase($OutFile, ";LANGID=0x0409;CP=1252;COUNTRY=0", 64)

$views = @(
    "v_app_availability",
    "v_open_downtimes",
    "v_recent_checks",
    "v_failed_checks",
    "v_daily_uptime_7d"
)
foreach ($v in $views) {
    $td = $ws.CreateTableDef($v)
    $td.Connect = $connStr
    $td.SourceTableName = $v
    $ws.TableDefs.Append($td)
    Write-Output "linked view: $v"
}

# Сохранённые запросы Access (QueryDef) для форм просмотра статистики.
$queries = [ordered]@{
    "q_availability" = "SELECT app_name, last_status, uptime_24h_percent, checks_24h, failed_checks_24h FROM v_app_availability ORDER BY app_name"
    "q_open_downtimes" = "SELECT app_name, start_time, reason, ongoing_seconds FROM v_open_downtimes ORDER BY start_time DESC"
    "q_failed_checks" = "SELECT app_name, check_time, status, error_reason, error_message FROM v_failed_checks ORDER BY check_time DESC"
    "q_daily_uptime" = "SELECT app_name, day, total_checks, up_checks, down_checks, error_checks, checks_uptime_percent FROM v_daily_uptime_7d ORDER BY app_name, day DESC"
}
foreach ($name in $queries.Keys) {
    $q = $ws.CreateQueryDef($name, $queries[$name])
    Write-Output "query: $name"
}

# Локальная служебная таблица с параметрами главной формы.
$t = $ws.CreateTableDef("access_settings")
$t.Fields.Append($t.CreateField("setting_key", 10, 50))
$t.Fields.Append($t.CreateField("setting_value", 10, 255))
$ws.TableDefs.Append($t)
$rs = $ws.OpenRecordset("access_settings")
$rs.AddNew(); $rs.Fields("setting_key").Value = "FormTitle"; $rs.Fields("setting_value").Value = "Мониторинг сервисов F1 — статистика доступности"; $rs.Update()
$rs.AddNew(); $rs.Fields("setting_key").Value = "RefreshSec"; $rs.Fields("setting_value").Value = "60"; $rs.Update()
$rs.Close()

# Проверка чтения связанных данных через ODBC.
$rs = $ws.OpenRecordset("q_availability")
$i = 0
while (-not $rs.EOF -and $i -lt 10) {
    Write-Output ("row: " + $rs.Fields(0).Value + " | " + $rs.Fields(2).Value + " | " + $rs.Fields(3).Value)
    $rs.MoveNext(); $i++
}
$rs.Close()
$ws.Close()
Write-Output ("created: $OutFile (" + (Get-Item $OutFile).Length + " bytes)")
