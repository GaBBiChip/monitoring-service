#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка матрицы прав ролей PostgreSQL и параметров SSL/pg_hba.

Запускает от имени каждой роли разрешённые и запрещённые операции,
сверяет результат с ожидаемым и сохраняет журнал docs/logs/privileges.log.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PSQL = os.environ.get("PSQL", r"C:\pg\pgsql\bin\psql.exe")
LOG = ROOT / "docs" / "logs" / "privileges.log"

PASSWORDS = {
    "postgres": "postgres",
    "f1_owner": "F1_owner_2026!",
    "f1_app": "F1_app_2026!",
    "f1_analyst": "F1_analyst_2026!",
    "f1_auditor": "F1_auditor_2026!",
    "f1_backup": "F1_backup_2026!",
}

# (роль, описание проверки, SQL, ожидается успех?, sslmode)
CHECKS = [
    ("f1_app", "SELECT apps (чтение приложений)", "SELECT count(*) FROM apps", True, "require"),
    ("f1_app", "INSERT/UPDATE/DELETE apps", "BEGIN; INSERT INTO apps(name,url,check_interval_sec) VALUES ('Priv Check','https://example.com',60); UPDATE apps SET check_interval_sec=61 WHERE name='Priv Check'; DELETE FROM apps WHERE name='Priv Check'; ROLLBACK;", True, "require"),
    ("f1_app", "INSERT health_checks", "BEGIN; INSERT INTO health_checks(app_id,check_time,status) VALUES (1,LOCALTIMESTAMP,'UP'); ROLLBACK;", True, "require"),
    ("f1_app", "DELETE health_checks (запрещено)", "BEGIN; DELETE FROM health_checks WHERE id=-1; ROLLBACK;", False, "require"),
    ("f1_app", "SELECT audit_log (запрещено)", "SELECT count(*) FROM audit_log", False, "require"),
    ("f1_app", "SELECT username,password_hash,role,enabled (разрешено)", "SELECT username, password_hash, role, enabled FROM users", True, "require"),
    ("f1_app", "SELECT created_at FROM users (запрещено)", "SELECT created_at FROM users", False, "require"),
    ("f1_app", "UPDATE users (запрещено)", "BEGIN; UPDATE users SET enabled = enabled WHERE id = 1; ROLLBACK;", False, "require"),
    ("f1_app", "INSERT backup_log (запрещено)", "INSERT INTO backup_log(backup_type,file_name,file_size_bytes,duration_ms,status) VALUES ('FULL','x',0,0,'SUCCESS')", False, "require"),
    ("f1_app", "CALL sp_log_backup (запрещено)", "CALL sp_log_backup('FULL','x',0,0,'SUCCESS',NULL)", False, "require"),
    ("f1_app", "EXECUTE calc_uptime (разрешено)", "SELECT calc_uptime(1, TIMESTAMP '2026-12-15 00:00:00', TIMESTAMP '2026-12-19 00:00:00')", True, "require"),
    ("f1_analyst", "SELECT v_app_availability (разрешено)", "SELECT app_name, uptime_24h_percent FROM v_app_availability", True, "require"),
    ("f1_analyst", "SELECT v_daily_uptime_7d (разрешено)", "SELECT count(*) FROM v_daily_uptime_7d", True, "require"),
    ("f1_analyst", "SELECT apps (напрямую запрещено)", "SELECT count(*) FROM apps", False, "require"),
    ("f1_analyst", "INSERT apps (запрещено)", "INSERT INTO apps(name,url,check_interval_sec) VALUES ('Analyst','https://example.com',60)", False, "require"),
    ("f1_analyst", "SELECT audit_log (запрещено)", "SELECT count(*) FROM audit_log", False, "require"),
    ("f1_analyst", "SELECT v_audit_recent (не назначено)", "SELECT count(*) FROM v_audit_recent", False, "require"),
    ("f1_auditor", "SELECT v_audit_recent (разрешено)", "SELECT count(*) FROM v_audit_recent", True, "require"),
    ("f1_auditor", "SELECT v_backup_summary (разрешено)", "SELECT count(*) FROM v_backup_summary", True, "require"),
    ("f1_auditor", "SELECT audit_log напрямую (запрещено)", "SELECT count(*) FROM audit_log", False, "require"),
    ("f1_auditor", "SELECT apps (запрещено)", "SELECT count(*) FROM apps", False, "require"),
    ("f1_auditor", "INSERT audit_log (запрещено)", "INSERT INTO audit_log(table_name,operation) VALUES ('apps','INSERT')", False, "require"),
    ("f1_backup", "SELECT всех таблиц (разрешено)", "SELECT count(*) FROM apps UNION ALL SELECT count(*) FROM audit_log", True, "require"),
    ("f1_backup", "INSERT backup_log напрямую (запрещено)", "INSERT INTO backup_log(backup_type,file_name,file_size_bytes,duration_ms,status) VALUES ('FULL','x',0,0,'SUCCESS')", False, "require"),
    ("f1_backup", "CALL sp_log_backup (разрешено)", "CALL sp_log_backup('FULL','priv_check.dump',0,0,'SUCCESS','Privilege check');", True, "require"),
    ("f1_backup", "DELETE apps (запрещено)", "BEGIN; DELETE FROM apps WHERE id = 1; ROLLBACK;", False, "require"),
    ("f1_app", "Подключение без SSL (должно быть отклонено)", "SELECT 1", False, "disable"),
    ("f1_app", "Проверка SSL-соединения", "SELECT ssl, version FROM pg_stat_ssl WHERE pid = pg_backend_pid()", True, "require"),
    ("f1_app", "Неверный пароль (должно быть отказано)", "SELECT 1", False, "require"),
]


def run_sql(user: str, sql: str, sslmode: str = "require", password: str | None = None):
    env = os.environ.copy()
    env["PGPASSWORD"] = password if password is not None else PASSWORDS[user]
    env["PGCLIENTENCODING"] = "UTF8"
    conn = f"host=localhost port=5432 dbname=f1_db user={user} sslmode={sslmode}"
    cmd = [PSQL, "-X", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-c", sql, conn]
    res = subprocess.run(cmd, env=env, capture_output=True, timeout=30)
    out = res.stdout.decode("utf-8", "replace").strip()
    err_lines = []
    for line in res.stderr.splitlines():
        try:
            err_lines.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            err_lines.append(line.decode("cp1251", "replace"))
    err = "\n".join(err_lines).strip()
    return res.returncode, out, err


def main() -> int:
    lines = []
    passed = 0
    failed = 0
    for role, desc, sql, expect_ok, sslmode in CHECKS:
        password = "wrong-password" if "Неверный пароль" in desc else None
        rc, out, err = run_sql(role, sql, sslmode, password)
        ok = (rc == 0)
        good = ok == expect_ok
        status = "PASS" if good else "FAIL"
        passed += good
        failed += (not good)
        detail = out.replace("\n", " | ")[:120] if ok else err.splitlines()[0][:160]
        lines.append(f"[{status}] role={role:<10} ssl={sslmode:<7} expected={'OK' if expect_ok else 'DENY'} actual={'OK' if ok else 'DENY'} :: {desc}")
        lines.append(f"         {detail}")
    # Очистка тестовой записи backup_log, созданной проверкой f1_backup
    env = os.environ.copy()
    env["PGPASSWORD"] = PASSWORDS["f1_owner"]
    env["PGCLIENTENCODING"] = "UTF8"
    subprocess.run(
        [PSQL, "-X", "-q", "-h", "localhost", "-p", "5432", "-U", "f1_owner", "-d", "f1_db",
         "-c", "DELETE FROM backup_log WHERE file_name = 'priv_check.dump';"],
        env=env, capture_output=True, timeout=30,
    )
    lines.append("")
    lines.append(f"ИТОГО: PASS={passed}, FAIL={failed}, всего={len(CHECKS)}")
    text = "\n".join(lines)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
