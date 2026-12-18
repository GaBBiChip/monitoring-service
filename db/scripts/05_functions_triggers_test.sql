-- ============================================================
-- Глава 7. Тестирование хранимых функций, процедур и триггеров
-- Выполняется от имени f1_owner. Все изменения откатываются.
-- ============================================================

\echo '=== 7.1. Функция calc_uptime: доступность за 15-19.12.2026 ==='
SELECT
    a.id,
    a.name,
    calc_uptime(a.id, TIMESTAMP '2026-12-15 00:00:00', TIMESTAMP '2026-12-19 00:00:00') AS uptime_percent
FROM apps a
ORDER BY a.id;

\echo '=== calc_uptime: доступность всех приложений (p_app_id IS NULL) ==='
SELECT calc_uptime(NULL, TIMESTAMP '2026-12-15 00:00:00', TIMESTAMP '2026-12-19 00:00:00') AS uptime_all_percent;

\echo '=== calc_uptime: обработка ошибок (некорректный интервал и неизвестное приложение) ==='
DO $$
BEGIN
    PERFORM calc_uptime(1, TIMESTAMP '2026-12-19 00:00:00', TIMESTAMP '2026-12-15 00:00:00');
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Ожидаемая ошибка: SQLSTATE=%, %', SQLSTATE, SQLERRM;
END;
$$;

DO $$
BEGIN
    PERFORM calc_uptime(999, TIMESTAMP '2026-12-15 00:00:00', TIMESTAMP '2026-12-19 00:00:00');
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Ожидаемая ошибка: SQLSTATE=%, %', SQLSTATE, SQLERRM;
END;
$$;

\echo '=== 7.1. Процедура sp_log_backup: успешное выполнение и ошибка статуса ==='
CALL sp_log_backup('FULL', 'test_full_20261218.dump', 1048576, 1250, 'SUCCESS', 'Тестовый вызов процедуры');
SELECT backup_type, file_name, file_size_bytes, duration_ms, status, message, created_by
  FROM backup_log
 ORDER BY id DESC
 LIMIT 1;

\echo '=== 7.1. Процедура sp_log_backup: вызов с недопустимым статусом ==='
\set ON_ERROR_STOP off
CALL sp_log_backup('FULL', 'test_bad_status.dump', 0, 0, 'UNKNOWN', 'Проверка обработки ошибки');
\set ON_ERROR_STOP on

SELECT backup_type, file_name, status, message, created_by
  FROM backup_log
 ORDER BY id DESC
 LIMIT 2;

DELETE FROM backup_log WHERE file_name IN ('test_full_20261218.dump', 'test_bad_status.dump');

\echo '=== 7.2. Триггеры: аудит, синхронизация статуса, расчёт длительности ==='
BEGIN;
INSERT INTO apps (name, url, check_interval_sec)
VALUES ('Trigger Test App', 'https://example.com/health', 90)
RETURNING id \gset

SELECT table_name, operation, record_id, changed_by, new_data->>'name' AS new_name
  FROM audit_log
 WHERE record_id = :id AND table_name = 'apps'
 ORDER BY id DESC
 LIMIT 1;

INSERT INTO health_checks (app_id, check_time, status, error_reason, source)
VALUES (:id, TIMESTAMP '2026-12-18 12:00:00', 'DOWN', 'HTTP_503', 'TriggerTest');

SELECT id, last_status, last_checked_at
  FROM apps
 WHERE id = :id;

INSERT INTO downtime_periods (app_id, start_time, end_time, reason)
VALUES (:id, TIMESTAMP '2026-12-18 12:00:00', TIMESTAMP '2026-12-18 12:20:00', 'DOWN: HTTP 503')
RETURNING id, duration_sec;

\echo '=== 7.2. Триггер запрета удаления последнего активного администратора ==='
SAVEPOINT before_admin_delete;
\set ON_ERROR_STOP off
DELETE FROM users WHERE username = 'admin';
\set ON_ERROR_STOP on
ROLLBACK TO SAVEPOINT before_admin_delete;
SELECT 'администратор сохранён' AS result, COUNT(*) AS admin_count
  FROM users
 WHERE role = 'ADMIN' AND enabled;

ROLLBACK;
