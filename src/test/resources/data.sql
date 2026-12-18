INSERT INTO apps (name, url, check_interval_sec, is_active) VALUES
    ('OpenF1 API', 'https://api.openf1.org/v1/sessions?session_type=Race&session_key=latest', 300, TRUE),
    ('Test Service', 'https://example.com/actuator/health', 60, TRUE);

INSERT INTO standings (name, points, number, team) VALUES
    ('Max Verstappen', 400, '1', 'Red Bull Racing'),
    ('Lando Norris', 350, '4', 'McLaren'),
    ('Charles Leclerc', 300, '16', 'Ferrari');

-- Проверки приложения 1 за 08.12.2026: один период недоступности 10:00–10:10.
INSERT INTO health_checks (app_id, check_time, status, response_time_ms, error_message, error_reason, source) VALUES
    (1, '2026-12-08 09:55:00', 'UP', 120, NULL, NULL, 'HealthCheck'),
    (1, '2026-12-08 10:00:00', 'DOWN', NULL, 'HTTP 503', 'HTTP_503', 'HealthCheck'),
    (1, '2026-12-08 10:05:00', 'ERROR', NULL, 'request timed out', 'TIMEOUT', 'HealthCheck'),
    (1, '2026-12-08 10:10:00', 'UP', 140, NULL, NULL, 'HealthCheck'),
    (1, '2026-12-08 10:15:00', 'UP', 110, NULL, NULL, 'HealthCheck');

INSERT INTO downtime_periods (app_id, start_time, end_time, reason, duration_sec) VALUES
    (1, '2026-12-08 10:00:00', '2026-12-08 10:10:00', 'DOWN: HTTP 503', 600);

-- Проверки приложения 2 для теста агрегатора.
INSERT INTO health_checks (app_id, check_time, status, response_time_ms, error_message, error_reason, source) VALUES
    (2, '2026-12-08 08:00:00', 'UP', 50, NULL, NULL, 'HealthCheck'),
    (2, '2026-12-08 08:05:00', 'DOWN', NULL, 'HTTP 500', 'HTTP_500', 'HealthCheck'),
    (2, '2026-12-08 08:10:00', 'ERROR', NULL, 'ConnectException', 'NETWORK', 'HealthCheck'),
    (2, '2026-12-08 08:15:00', 'UP', 60, NULL, NULL, 'HealthCheck'),
    (2, '2026-12-08 08:20:00', 'DOWN', NULL, 'HTTP 429', 'HTTP_429', 'HealthCheck');
