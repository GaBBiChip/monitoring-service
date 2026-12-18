-- ============================================================
-- Глава 3. Проверка ссылочной целостности и ограничений
-- Выполняется от имени f1_owner. Все изменения откатываются.
-- ============================================================

\echo '=== 3.3. Вставка дочерней записи без существующего родителя ==='
DO $$
BEGIN
    INSERT INTO health_checks (app_id, check_time, status)
    VALUES (9999, LOCALTIMESTAMP, 'UP');
EXCEPTION WHEN foreign_key_violation THEN
    RAISE NOTICE 'Ожидаемая ошибка FK (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;

\echo '=== 3.3. ON DELETE CASCADE: удаление приложения удаляет его проверки ==='
BEGIN;
SELECT COUNT(*) AS checks_before FROM health_checks WHERE app_id = 1;
DELETE FROM apps WHERE id = 1;
SELECT COUNT(*) AS checks_after_delete FROM health_checks WHERE app_id = 1;
ROLLBACK;

\echo '=== 3.3. ON UPDATE CASCADE: изменение id приложения распространяется на дочерние строки ==='
BEGIN;
UPDATE apps SET id = 100 WHERE id = 1;
SELECT COUNT(*) AS checks_with_new_app_id FROM health_checks WHERE app_id = 100;
ROLLBACK;

\echo '=== 3.3. ON DELETE RESTRICT: запрет удаления роли, на которую ссылаются пользователи ==='
DO $$
BEGIN
    DELETE FROM roles WHERE code = 'ADMIN';
EXCEPTION WHEN foreign_key_violation THEN
    RAISE NOTICE 'Ожидаемая ошибка FK RESTRICT (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;

\echo '=== 5.1. CHECK-ограничения ==='
DO $$
BEGIN
    INSERT INTO health_checks (app_id, check_time, status)
    VALUES (1, LOCALTIMESTAMP, 'UNKNOWN');
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'Ожидаемая ошибка CHECK status (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;

DO $$
BEGIN
    INSERT INTO apps (name, url, check_interval_sec)
    VALUES ('Too Frequent', 'https://example.com', 5);
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'Ожидаемая ошибка CHECK interval (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;

DO $$
BEGIN
    INSERT INTO users (username, password_hash, role)
    VALUES ('bad_user', 'plain-password', 'API');
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'Ожидаемая ошибка CHECK password_hash (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;

\echo '=== 7.2. Проверка триггера длительности периода недоступности ==='
DO $$
BEGIN
    INSERT INTO downtime_periods (app_id, start_time, end_time, reason)
    VALUES (1, TIMESTAMP '2026-12-18 10:00:00', TIMESTAMP '2026-12-18 09:50:00', 'Некорректный интервал');
EXCEPTION WHEN others THEN
    RAISE NOTICE 'Ожидаемая ошибка триггера (SQLSTATE=%): %', SQLSTATE, SQLERRM;
END;
$$;
