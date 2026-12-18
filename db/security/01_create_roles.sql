-- ============================================================
-- Создание ролей СУБД PostgreSQL (выполнять от имени postgres)
-- Пароли приведены для учебного стенда; в production менять.
-- ============================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'f1_owner') THEN
        CREATE ROLE f1_owner LOGIN PASSWORD 'F1_owner_2026!';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'f1_app') THEN
        CREATE ROLE f1_app LOGIN PASSWORD 'F1_app_2026!';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'f1_analyst') THEN
        CREATE ROLE f1_analyst LOGIN PASSWORD 'F1_analyst_2026!';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'f1_auditor') THEN
        CREATE ROLE f1_auditor LOGIN PASSWORD 'F1_auditor_2026!';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'f1_backup') THEN
        CREATE ROLE f1_backup LOGIN PASSWORD 'F1_backup_2026!';
    END IF;
END
$$;

-- Роль-владелец объектов схемы не должна быть суперпользователем
ALTER ROLE f1_owner   NOSUPERUSER NOCREATEDB NOCREATEROLE LOGIN PASSWORD 'F1_owner_2026!';
ALTER ROLE f1_app     NOSUPERUSER NOCREATEDB NOCREATEROLE LOGIN PASSWORD 'F1_app_2026!';
ALTER ROLE f1_analyst NOSUPERUSER NOCREATEDB NOCREATEROLE LOGIN PASSWORD 'F1_analyst_2026!';
ALTER ROLE f1_auditor NOSUPERUSER NOCREATEDB NOCREATEROLE LOGIN PASSWORD 'F1_auditor_2026!';
ALTER ROLE f1_backup  NOSUPERUSER NOCREATEDB NOCREATEROLE LOGIN PASSWORD 'F1_backup_2026!';

-- Ограничение одновременных соединений для служебных ролей
ALTER ROLE f1_app     CONNECTION LIMIT 20;
ALTER ROLE f1_analyst CONNECTION LIMIT 5;
ALTER ROLE f1_auditor CONNECTION LIMIT 5;
ALTER ROLE f1_backup  CONNECTION LIMIT 2;
