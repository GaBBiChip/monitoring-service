-- ============================================================
-- Разграничение прав доступа (выполнять после миграций Flyway
-- от имени f1_owner или postgres, подключившись к f1_db)
-- ============================================================

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO f1_app, f1_analyst, f1_auditor, f1_backup;
GRANT ALL ON SCHEMA public TO f1_owner;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC, f1_app, f1_analyst, f1_auditor, f1_backup;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, f1_app, f1_analyst, f1_auditor, f1_backup;

-- ------------------------------------------------------------
-- f1_app — роль приложения (минимально необходимые права)
-- ------------------------------------------------------------
GRANT SELECT (username, password_hash, role, enabled), INSERT (username, password_hash, role, enabled)
    ON users TO f1_app;
GRANT SELECT (code, description) ON roles TO f1_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON apps TO f1_app;
GRANT SELECT, INSERT ON health_checks TO f1_app;
GRANT SELECT, INSERT, DELETE ON downtime_periods TO f1_app;
GRANT SELECT, INSERT, DELETE ON standings TO f1_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO f1_app;
GRANT EXECUTE ON FUNCTION calc_uptime(INTEGER, TIMESTAMP, TIMESTAMP) TO f1_app;

-- Прямой доступ к audit_log, backup_log и ролям СУБД роли f1_app не выдаётся:
-- записи в журналы выполняют SECURITY DEFINER-функции/триггеры.

-- ------------------------------------------------------------
-- f1_analyst — аналитик / MS Access: только представления
-- ------------------------------------------------------------
GRANT SELECT ON
    v_app_availability,
    v_open_downtimes,
    v_recent_checks,
    v_failed_checks,
    v_daily_uptime_7d
TO f1_analyst;

-- В PostgreSQL 16 представления созданы с security_invoker = false
-- (поведение по умолчанию): доступ к базовым таблицам не требуется.
REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM f1_analyst;

-- ------------------------------------------------------------
-- f1_auditor — аудитор: только журналы через представления
-- ------------------------------------------------------------
GRANT SELECT ON v_audit_recent, v_backup_summary TO f1_auditor;

-- ------------------------------------------------------------
-- f1_backup — резервное копирование: чтение всех таблиц
-- и вызов процедуры журналирования бэкапа
-- ------------------------------------------------------------
GRANT SELECT ON ALL TABLES IN SCHEMA public TO f1_backup;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO f1_backup;
GRANT EXECUTE ON PROCEDURE sp_log_backup(VARCHAR, VARCHAR, BIGINT, BIGINT, VARCHAR, TEXT) TO f1_backup;

-- ------------------------------------------------------------
-- Отзыв публичных прав на выполнения функций
-- ------------------------------------------------------------
REVOKE ALL ON FUNCTION calc_uptime(INTEGER, TIMESTAMP, TIMESTAMP) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION calc_uptime(INTEGER, TIMESTAMP, TIMESTAMP) TO f1_app, f1_analyst, f1_backup;
REVOKE ALL ON PROCEDURE sp_log_backup(VARCHAR, VARCHAR, BIGINT, BIGINT, VARCHAR, TEXT) FROM PUBLIC;

-- Права на будущие объекты, создаваемые f1_owner
ALTER DEFAULT PRIVILEGES FOR ROLE f1_owner IN SCHEMA public
    GRANT SELECT ON TABLES TO f1_backup;
