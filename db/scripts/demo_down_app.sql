INSERT INTO apps (name, url, check_interval_sec, is_active)
VALUES ('Demo Down Service', 'http://127.0.0.1:65500/actuator/health', 60, TRUE)
ON CONFLICT (name) DO NOTHING;
