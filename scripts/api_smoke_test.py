#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Дымовой тест REST API сервиса мониторинга (Basic Auth, роли, SQL-инъекции)."""
from __future__ import annotations

import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "docs" / "logs" / "api_checks.log"
RESULTS = []


def call(method: str, path: str, user: str | None = None, password: str | None = None,
         body: dict | None = None, headers: dict | None = None):
    url = BASE + path
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    if user is not None:
        token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
        hdrs["Authorization"] = "Basic " + token
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, str(e)


def check(name: str, method: str, path: str, expected: int, **kw):
    status, raw = call(method, path, **kw)
    ok = status == expected
    snippet = raw.replace("\n", " ")[:260]
    RESULTS.append((ok, name, method, path, expected, status, snippet))
    return status, raw


def main() -> int:
    # Ожидание запуска приложения
    for _ in range(30):
        status, _ = call("GET", "/actuator/health")
        if status == 200:
            break
        time.sleep(1)

    s, raw = check("Health endpoint без авторизации", "GET", "/actuator/health", 200)
    health = json.loads(raw) if s == 200 else {}

    check("Статистика без авторизации — 401", "GET",
          "/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00", 401)
    s, raw = check("Статистика с ролью API — 200", "GET",
                   "/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00", 200,
                   user="api", password="api123")
    uptime = json.loads(raw) if s == 200 else {}
    check("Список недоступностей — 200", "GET",
          "/api/stats/downtimes?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00", 200,
          user="api", password="api123")
    check("Пользователь API не может создавать приложения — 403", "POST", "/api/admin/apps", 403,
          user="api", password="api123",
          body={"name": "Forbidden App", "url": "https://example.com/health", "checkIntervalSec": 120})
    check("Неверный пароль — 401", "GET", "/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00", 401,
          user="api", password="wrong")
    check("SQL-инъекция в логине — 401", "GET", "/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00", 401,
          user="api' OR '1'='1", password="x")
    check("SQL-инъекция в параметре appId — 400", "GET",
          "/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00&appId=1%20OR%201=1", 400,
          user="api", password="api123")
    check("Некорректный интервал дат — 400", "GET",
          "/api/stats/uptime?from=2026-12-19T00:00:00&to=2026-12-15T00:00:00", 400,
          user="api", password="api123")
    s, raw = check("Администратор создаёт приложение — 201", "POST", "/api/admin/apps", 201,
                   user="admin", password="admin123",
                   body={"name": "API Smoke Test", "url": "https://example.com/actuator/health", "checkIntervalSec": 120})
    created_id = None
    if s == 201:
        created_id = json.loads(raw).get("app", {}).get("id")
    check("Список приложений (ADMIN) — 200", "GET", "/api/admin/apps", 200,
          user="admin", password="admin123")
    if created_id is not None:
        check("Переключение активности приложения — 200", "POST", f"/api/admin/apps/{created_id}/toggle", 200,
              user="admin", password="admin123")
        check("Удаление тестового приложения — 200", "DELETE", f"/api/admin/apps/{created_id}", 200,
              user="admin", password="admin123")
    check("Повторное удаление — 404", "DELETE", f"/api/admin/apps/{created_id or 999999}", 404,
          user="admin", password="admin123")

    lines = []
    lines.append("=== Дымовой тест REST API сервиса мониторинга ===")
    lines.append(f"Base URL: {BASE}")
    lines.append(f"Health: {health.get('status')}, database: {health.get('components', {}).get('db', {}).get('details', {}).get('database')}, ssl: {health.get('components', {}).get('ssl', {}).get('status')}")
    lines.append(f"Uptime: {uptime}")
    lines.append("")
    passed = 0
    for ok, name, method, path, exp, act, snip in RESULTS:
        passed += ok
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {method} {path}")
        lines.append(f"       {name}: expected={exp}, actual={act}")
        lines.append(f"       response: {snip}")
    lines.append("")
    lines.append(f"ИТОГО: PASS={passed}, FAIL={len(RESULTS) - passed}, всего={len(RESULTS)}")
    text = "\n".join(lines)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
