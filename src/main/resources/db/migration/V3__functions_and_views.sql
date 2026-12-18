-- ============================================================
-- V3. Хранимые функции/процедуры и представления
-- ============================================================

-- ------------------------------------------------------------
-- Функция расчёта процента доступности за период
-- U = (Tобщ - Tнедост) / Tобщ * 100
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION calc_uptime(
    p_app_id INTEGER,
    p_from TIMESTAMP,
    p_to TIMESTAMP
)
RETURNS NUMERIC
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_window NUMERIC;
    v_overlap NUMERIC;
    v_downtime NUMERIC;
BEGIN
    IF p_from IS NULL OR p_to IS NULL OR p_from >= p_to THEN
        RAISE EXCEPTION 'Некорректный интервал: p_from (%) должен быть раньше p_to (%)', p_from, p_to
            USING ERRCODE = '22007';
    END IF;

    IF p_app_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM apps WHERE id = p_app_id) THEN
        RAISE EXCEPTION 'Приложение с id=% не найдено', p_app_id
            USING ERRCODE = 'P0002';
    END IF;

    v_window := EXTRACT(EPOCH FROM (p_to - p_from));

    SELECT COALESCE(SUM(
             CASE
                 WHEN LEAST(COALESCE(dp.end_time, LOCALTIMESTAMP), p_to)
                      > GREATEST(dp.start_time, p_from)
                 THEN EXTRACT(EPOCH FROM (
                          LEAST(COALESCE(dp.end_time, LOCALTIMESTAMP), p_to)
                          - GREATEST(dp.start_time, p_from)
                      ))
                 ELSE 0
             END
           ), 0)
      INTO v_overlap
      FROM downtime_periods dp
     WHERE (p_app_id IS NULL OR dp.app_id = p_app_id)
       AND dp.start_time < p_to
       AND COALESCE(dp.end_time, LOCALTIMESTAMP) > p_from;

    v_downtime := LEAST(v_overlap, v_window);

    RETURN ROUND(GREATEST(0, (v_window - v_downtime) / v_window * 100), 2);
END;
$$;

COMMENT ON FUNCTION calc_uptime(INTEGER, TIMESTAMP, TIMESTAMP) IS
    'Процент доступности приложения (или всех приложений при p_app_id IS NULL) за период';

-- ------------------------------------------------------------
-- Процедура регистрации результата резервного копирования
-- ------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_log_backup(
    p_backup_type VARCHAR,
    p_file_name VARCHAR,
    p_file_size BIGINT,
    p_duration_ms BIGINT,
    p_status VARCHAR,
    p_message TEXT DEFAULT NULL
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_started_at TIMESTAMP;
    v_type VARCHAR;
BEGIN
    IF p_status NOT IN ('SUCCESS', 'FAILED') THEN
        RAISE EXCEPTION 'Недопустимый статус резервной копии: %', p_status
            USING ERRCODE = '22023';
    END IF;

    v_type := CASE
        WHEN p_backup_type IN ('FULL', 'INCREMENTAL', 'DIFFERENTIAL', 'RESTORE_TEST')
            THEN p_backup_type
        ELSE 'FULL'
    END;

    v_started_at := LOCALTIMESTAMP - make_interval(secs => COALESCE(p_duration_ms, 0) / 1000.0);

    INSERT INTO backup_log (
        backup_type, file_name, file_size_bytes, duration_ms,
        status, started_at, finished_at, message, created_by
    ) VALUES (
        v_type, COALESCE(p_file_name, 'unknown'), GREATEST(COALESCE(p_file_size, 0), 0),
        GREATEST(COALESCE(p_duration_ms, 0), 0),
        p_status, v_started_at, LOCALTIMESTAMP, p_message, SESSION_USER
    );
EXCEPTION
    WHEN OTHERS THEN
        -- Фиксируем неуспешную попытку в журнале и не прерываем работу
        -- вызывающего скрипта: ошибка отражается в backup_log и предупреждении.
        INSERT INTO backup_log (
            backup_type, file_name, file_size_bytes, duration_ms,
            status, started_at, finished_at, message, created_by
        ) VALUES (
            'FULL', COALESCE(p_file_name, 'unknown'), GREATEST(COALESCE(p_file_size, 0), 0),
            GREATEST(COALESCE(p_duration_ms, 0), 0),
            'FAILED', LOCALTIMESTAMP, LOCALTIMESTAMP, SQLERRM, SESSION_USER
        );
        RAISE WARNING 'Ошибка журналирования резервной копии: %', SQLERRM;
END;
$$;

COMMENT ON PROCEDURE sp_log_backup(VARCHAR, VARCHAR, BIGINT, BIGINT, VARCHAR, TEXT) IS
    'Запись результата резервного копирования в backup_log с обработкой ошибок';

-- ------------------------------------------------------------
-- Представления для отчётов MS Access и аналитика
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW v_app_availability AS
SELECT
    a.id AS app_id,
    a.name AS app_name,
    a.url,
    a.is_active,
    a.last_status,
    a.last_checked_at,
    calc_uptime(a.id, LOCALTIMESTAMP - INTERVAL '24 hours', LOCALTIMESTAMP) AS uptime_24h_percent,
    (SELECT COUNT(*) FROM health_checks hc
      WHERE hc.app_id = a.id
        AND hc.check_time >= LOCALTIMESTAMP - INTERVAL '24 hours') AS checks_24h,
    (SELECT COUNT(*) FROM health_checks hc
      WHERE hc.app_id = a.id
        AND hc.check_time >= LOCALTIMESTAMP - INTERVAL '24 hours'
        AND hc.status <> 'UP') AS failed_checks_24h
FROM apps a;

CREATE OR REPLACE VIEW v_open_downtimes AS
SELECT
    dp.id AS downtime_id,
    a.name AS app_name,
    dp.start_time,
    dp.reason,
    ROUND(EXTRACT(EPOCH FROM (LOCALTIMESTAMP - dp.start_time)))::BIGINT AS ongoing_seconds
FROM downtime_periods dp
JOIN apps a ON a.id = dp.app_id
WHERE dp.end_time IS NULL;

CREATE OR REPLACE VIEW v_recent_checks AS
SELECT
    hc.id AS check_id,
    a.name AS app_name,
    hc.check_time,
    hc.status,
    hc.response_time_ms,
    hc.error_reason,
    hc.error_message,
    hc.source
FROM health_checks hc
JOIN apps a ON a.id = hc.app_id
ORDER BY hc.check_time DESC, hc.id DESC
LIMIT 100;

CREATE OR REPLACE VIEW v_failed_checks AS
SELECT
    hc.id AS check_id,
    a.name AS app_name,
    hc.check_time,
    hc.status,
    hc.error_reason,
    hc.error_message
FROM health_checks hc
JOIN apps a ON a.id = hc.app_id
WHERE hc.status <> 'UP'
ORDER BY hc.check_time DESC, hc.id DESC
LIMIT 100;

CREATE OR REPLACE VIEW v_daily_uptime_7d AS
SELECT
    a.id AS app_id,
    a.name AS app_name,
    d::date AS day,
    COUNT(hc.id) AS total_checks,
    COUNT(hc.id) FILTER (WHERE hc.status = 'UP') AS up_checks,
    COUNT(hc.id) FILTER (WHERE hc.status = 'DOWN') AS down_checks,
    COUNT(hc.id) FILTER (WHERE hc.status = 'ERROR') AS error_checks,
    COALESCE(ROUND(
        100.0 * COUNT(hc.id) FILTER (WHERE hc.status = 'UP') / NULLIF(COUNT(hc.id), 0), 2
    ), 0) AS checks_uptime_percent
FROM apps a
CROSS JOIN generate_series(
    CURRENT_DATE - INTERVAL '6 days',
    CURRENT_DATE,
    INTERVAL '1 day'
) AS d
LEFT JOIN health_checks hc
    ON hc.app_id = a.id
   AND hc.check_time >= d
   AND hc.check_time < d + INTERVAL '1 day'
GROUP BY a.id, a.name, d
ORDER BY a.name, d DESC;

CREATE OR REPLACE VIEW v_audit_recent AS
SELECT
    id AS audit_id,
    table_name,
    operation,
    record_id,
    changed_by,
    client_addr,
    changed_at,
    old_data,
    new_data
FROM audit_log
ORDER BY changed_at DESC, id DESC
LIMIT 200;

CREATE OR REPLACE VIEW v_backup_summary AS
SELECT
    id AS backup_id,
    backup_type,
    file_name,
    ROUND(file_size_bytes / 1024.0 / 1024.0, 2) AS file_size_mb,
    duration_ms,
    status,
    started_at,
    finished_at,
    message,
    created_by
FROM backup_log
ORDER BY started_at DESC, id DESC
LIMIT 200;
