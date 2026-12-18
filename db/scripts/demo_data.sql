-- ============================================================
-- Демонстрационные данные за период практики 15.12.2026–18.12.2026
-- Выполнять от имени f1_owner (или postgres) после миграций.
-- ============================================================

-- История проверок каждые 15 минут для двух приложений OpenF1
WITH slots AS (
    SELECT
        a.id AS app_id,
        gs AS check_time
    FROM apps a
    CROSS JOIN generate_series(
        TIMESTAMP '2026-12-15 00:00:00',
        TIMESTAMP '2026-12-18 19:30:00',
        INTERVAL '15 minutes'
    ) AS gs
    WHERE a.id IN (1, 2)
),
classified AS (
    SELECT
        app_id,
        check_time,
        CASE
            WHEN app_id = 1 AND check_time BETWEEN '2026-12-15 08:00' AND '2026-12-15 08:30' THEN 'DOWN'
            WHEN app_id = 1 AND check_time BETWEEN '2026-12-17 10:00' AND '2026-12-17 10:45' THEN 'DOWN'
            WHEN app_id = 1 AND check_time BETWEEN '2026-12-18 03:00' AND '2026-12-18 03:30' THEN 'DOWN'
            WHEN app_id = 2 AND check_time BETWEEN '2026-12-15 09:00' AND '2026-12-15 09:30' THEN 'DOWN'
            WHEN app_id = 2 AND check_time BETWEEN '2026-12-17 14:00' AND '2026-12-17 14:30' THEN 'ERROR'
            WHEN app_id = 2 AND check_time BETWEEN '2026-12-18 12:00' AND '2026-12-18 12:15' THEN 'ERROR'
            ELSE 'UP'
        END AS status
    FROM slots
)
INSERT INTO health_checks (app_id, check_time, status, response_time_ms, error_message, error_reason, source)
SELECT
    app_id,
    check_time,
    status,
    CASE WHEN status = 'UP' THEN 75 + ((EXTRACT(MINUTE FROM check_time)::INT * 7) % 160) END,
    CASE
        WHEN status = 'DOWN'  THEN 'HTTP 503 для URL: https://api.openf1.org'
        WHEN status = 'ERROR' THEN 'request timed out'
        ELSE NULL
    END,
    CASE
        WHEN status = 'DOWN'  THEN CASE WHEN app_id = 2 THEN 'HTTP_429' ELSE 'HTTP_503' END
        WHEN status = 'ERROR' THEN 'TIMEOUT'
        ELSE NULL
    END,
    'SeedDemo'
FROM classified;

-- Периоды недоступности, соответствующие сериям неудачных проверок
INSERT INTO downtime_periods (app_id, start_time, end_time, reason, duration_sec) VALUES
    (1, '2026-12-15 08:00:00', '2026-12-15 08:45:00', 'DOWN: HTTP 503 для URL: https://api.openf1.org', 2700),
    (1, '2026-12-17 10:00:00', '2026-12-17 11:00:00', 'DOWN: HTTP 503 для URL: https://api.openf1.org', 3600),
    (1, '2026-12-18 03:00:00', '2026-12-18 03:45:00', 'DOWN: HTTP 503 для URL: https://api.openf1.org', 2700),
    (2, '2026-12-15 09:00:00', '2026-12-15 09:45:00', 'DOWN: HTTP 503 для URL: https://api.openf1.org', 2700),
    (2, '2026-12-17 14:00:00', '2026-12-17 14:45:00', 'ERROR: request timed out', 2700),
    (2, '2026-12-18 12:00:00', '2026-12-18 12:30:00', 'ERROR: request timed out', 1800);
