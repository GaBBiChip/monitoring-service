-- ============================================================
-- Создание базы данных f1_db (выполнять от имени postgres)
-- ============================================================

SELECT 'CREATE DATABASE f1_db OWNER f1_owner ENCODING ''UTF8'' TEMPLATE template0'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'f1_db')\gexec

ALTER DATABASE f1_db OWNER TO f1_owner;

REVOKE ALL ON DATABASE f1_db FROM PUBLIC;
GRANT CONNECT ON DATABASE f1_db TO f1_owner, f1_app, f1_analyst, f1_auditor, f1_backup;
