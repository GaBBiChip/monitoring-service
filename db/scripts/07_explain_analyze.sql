-- ============================================================
-- Глава 4.3. Анализ планов выполнения запросов (EXPLAIN ANALYZE)
-- ============================================================

\echo '=== План 1. Последние проверки приложения по индексу idx_health_app_time ==='
EXPLAIN (ANALYZE, BUFFERS, COSTS ON, TIMING ON)
SELECT hc.check_time, hc.status, hc.response_time_ms
  FROM health_checks hc
 WHERE hc.app_id = 1
   AND hc.check_time >= TIMESTAMP '2026-12-18 00:00:00'
 ORDER BY hc.check_time DESC
 LIMIT 20;

\echo '=== План 2. Сбои приложения с использованием частичного индекса idx_health_failures ==='
SET enable_seqscan = off;
EXPLAIN (ANALYZE, BUFFERS)
SELECT hc.check_time, hc.status, hc.error_reason
  FROM health_checks hc
 WHERE hc.app_id = 1
   AND hc.status <> 'UP'
   AND hc.check_time >= TIMESTAMP '2026-12-15 00:00:00'
 ORDER BY hc.check_time DESC;

\echo '=== План 3. Незакрытые периоды недоступности (частичный индекс idx_downtime_open) ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT dp.id, a.name, dp.start_time, dp.reason
  FROM downtime_periods dp
  JOIN apps a ON a.id = dp.app_id
 WHERE dp.end_time IS NULL;

\echo '=== План 4. Агрегат за 24 часа по представлению v_app_availability ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT app_id, app_name, uptime_24h_percent, checks_24h, failed_checks_24h
  FROM v_app_availability
 ORDER BY app_id;

\echo '=== План 5. Журнал аудита по индексу idx_audit_table_time ==='
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, operation, record_id, changed_at
  FROM audit_log
 WHERE table_name = 'apps'
 ORDER BY changed_at DESC
 LIMIT 20;

RESET enable_seqscan;
