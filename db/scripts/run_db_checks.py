#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Запуск SQL-сценариев проверки БД и сохранение журналов в docs/logs."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PSQL = os.environ.get("PSQL", r"C:\pg\pgsql\bin\psql.exe")
LOGS = ROOT / "docs" / "logs"
LOGS.mkdir(parents=True, exist_ok=True)

SCRIPTS = [
    ("06_integrity_checks.sql", "integrity_checks.log"),
    ("04_dml_transactions.sql", "dml_transactions.log"),
    ("05_functions_triggers_test.sql", "functions_triggers_test.log"),
    ("07_explain_analyze.sql", "explain_analyze.log"),
]


def decode_mixed(raw: bytes) -> str:
    """Декодирует вывод psql: сообщения сервера в UTF-8, клиента — в cp1251."""
    out = []
    for line in raw.splitlines(keepends=True):
        try:
            out.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            out.append(line.decode("cp1251", "replace"))
    return "".join(out)


def run(script: str, log_name: str, user: str = "f1_owner") -> int:
    env = os.environ.copy()
    env["PGPASSWORD"] = "F1_owner_2026!" if user == "f1_owner" else env.get("PGPASSWORD", "")
    env["PGCLIENTENCODING"] = "UTF8"
    cmd = (
        f'chcp 65001>nul && "{PSQL}" -X -P footer=off -h localhost -p 5432 -U {user} -d f1_db '
        f'-v ON_ERROR_STOP=1 -f "{ROOT / "db" / "scripts" / script}"'
    )
    up = subprocess.run(cmd, shell=True, env=env, capture_output=True)
    text = up.stdout.decode("utf-8", "replace")
    if up.stderr:
        text += "\n--- stderr ---\n" + decode_mixed(up.stderr)
    out = LOGS / log_name
    out.write_text(text, encoding="utf-8")
    print(f"{script}: exit={up.returncode}, log={out} ({len(text)} chars)")
    if up.returncode != 0:
        print(text[-2000:])
    return up.returncode


if __name__ == "__main__":
    rc = 0
    for script, log in SCRIPTS:
        rc = max(rc, run(script, log))
    sys.exit(rc)
