# -*- coding: utf-8 -*-
"""CASE-диаграммы и схема взаимодействия компонентов для отчёта по ПП ПМ.11."""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
F_REG = r"C:\Windows\Fonts\times.ttf"
F_BOLD = r"C:\Windows\Fonts\timesbd.ttf"
F_SANS = r"C:\Windows\Fonts\arial.ttf"
F_SANS_BOLD = r"C:\Windows\Fonts\arialbd.ttf"


def font(path: str, size: int):
    return ImageFont.truetype(path, size)


class Diagram:
    def __init__(self, w: int, h: int, title: str):
        self.img = Image.new("RGB", (w, h), "white")
        self.d = ImageDraw.Draw(self.img)
        self.w, self.h = w, h
        self.d.rectangle([10, 10, w - 10, h - 10], outline="#B7C4D6", width=2)
        f = font(F_SANS_BOLD, 30)
        bb = self.d.textbbox((0, 0), title, font=f)
        self.d.text(((w - (bb[2] - bb[0])) / 2, 22), title, font=f, fill="#14213D")

    def table(self, x: int, y: int, w: int, title: str, rows, color: str, row_h: int = 33,
              header_h: int = 40, fs: int = 25, fh: int = 28):
        fh_font = font(F_SANS_BOLD, fh)
        fr = font(F_SANS, fs)
        fpk = font(F_SANS_BOLD, fs)
        pad = 8
        h = header_h + len(rows) * row_h + 6
        self.d.rounded_rectangle([x + 4, y + 4, x + w + 4, y + h + 4], radius=10, fill="#D9E2EC")
        self.d.rounded_rectangle([x, y, x + w, y + h], radius=10, fill="white", outline=color, width=3)
        self.d.rounded_rectangle([x, y, x + w, y + header_h], radius=10, fill=color)
        self.d.rectangle([x, y + header_h - 10, x + w, y + header_h], fill=color)
        tb = self.d.textbbox((0, 0), title, font=fh_font)
        self.d.text((x + (w - (tb[2] - tb[0])) / 2, y + 5), title, font=fh_font, fill="white")
        cy = y + header_h + 3
        for i, row in enumerate(rows):
            if i % 2 == 1:
                self.d.rectangle([x + 2, cy, x + w - 2, cy + row_h], fill="#F6F9FC")
            if isinstance(row, tuple):
                name, typ = row
                bold = name.startswith("*") or name.startswith("#")
                label = name.lstrip("*#")
                fnt = fpk if bold else fr
                col = color if bold else "#1B1B1B"
                self.d.text((x + pad, cy + 4), label, font=fnt, fill=col)
                if typ:
                    tb2 = self.d.textbbox((0, 0), typ, font=fr)
                    self.d.text((x + w - pad - (tb2[2] - tb2[0]), cy + 5), typ, font=fr, fill="#4A5568")
            else:
                self.d.text((x + pad, cy + 4), row, font=fr, fill="#1B1B1B")
            cy += row_h
        return (x, y, x + w, y + h)

    def arrow(self, p1, p2, color="#334E68", width=4, dashed=False, label="", lfont=22):
        x1, y1 = p1
        x2, y2 = p2
        if dashed:
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist:
                dx, dy = (x2 - x1) / dist, (y2 - y1) / dist
                pos = 0
                while pos < dist:
                    end = min(pos + 12, dist)
                    self.d.line([(x1 + dx * pos, y1 + dy * pos), (x1 + dx * end, y1 + dy * end)], fill=color, width=width)
                    pos += 20
        else:
            self.d.line([p1, p2], fill=color, width=width)
        ang = math.atan2(y2 - y1, x2 - x1)
        size = 14
        self.d.polygon([(x2, y2),
                        (x2 + size * math.cos(ang + 2.7), y2 + size * math.sin(ang + 2.7)),
                        (x2 + size * math.cos(ang - 2.7), y2 + size * math.sin(ang - 2.7))], fill=color)
        if label:
            f = font(F_SANS, lfont)
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            bb = self.d.textbbox((0, 0), label, font=f)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            self.d.rectangle([mx - tw / 2 - 5, my - th / 2 - 3, mx + tw / 2 + 5, my + th / 2 + 3], fill="white")
            self.d.text((mx - tw / 2, my - th / 2 - 2), label, font=f, fill=color)

    def poly_arrow(self, points, color="#334E68", width=4):
        for a, b in zip(points, points[1:]):
            self.d.line([a, b], fill=color, width=width)
        self.arrow(points[-2], points[-1], color=color, width=width)

    def card(self, p, label, color="#B42318"):
        f = font(F_SANS_BOLD, 24)
        x, y = p
        self.d.rectangle([x - 14, y - 15, x + 14, y + 15], fill="white")
        bb = self.d.textbbox((0, 0), label, font=f)
        self.d.text((x - (bb[2] - bb[0]) / 2, y - (bb[3] - bb[1]) / 2 - 3), label, font=f, fill=color)

    def note(self, x, y, text, color="#14213D", size=24):
        self.d.multiline_text((x, y), text, font=font(F_SANS, size), fill=color, spacing=8)

    def save(self, name: str):
        path = OUT / name
        self.img.save(path, dpi=(200, 200))
        print("saved", path, self.img.size)


def logical_diagram():
    d = Diagram(1700, 1220, "Логическая модель базы данных f1_db")
    c1 = "#2F5D8A"
    roles = d.table(40, 100, 400, "roles", [("#code", "PK"), ("description", "")], c1)
    users = d.table(40, 290, 400, "users", [
        ("#id", "PK"), ("username", "UNIQUE"), ("password_hash", ""), ("*role", "FK"), ("enabled", ""), ("created_at", "")
    ], c1)
    stand = d.table(40, 720, 400, "standings", [("#id", "PK"), ("name", ""), ("points", ""), ("number", ""), ("team", "")], c1)
    apps = d.table(530, 100, 560, "apps", [
        ("#id", "PK"), ("name", "UNIQUE"), ("url", ""), ("check_interval_sec", ""),
        ("is_active", ""), ("last_status", ""), ("last_checked_at", ""), ("updated_at", ""), ("created_at", "")
    ], c1)
    checks = d.table(530, 540, 560, "health_checks", [
        ("#id", "PK"), ("*app_id", "FK"), ("check_time", ""), ("status", ""), ("response_time_ms", ""),
        ("error_reason", ""), ("error_message", ""), ("source", "")
    ], c1)
    down = d.table(530, 880, 560, "downtime_periods", [
        ("#id", "PK"), ("*app_id", "FK"), ("start_time", ""), ("end_time", ""), ("reason", ""), ("duration_sec", "")
    ], c1)
    audit = d.table(1200, 100, 460, "audit_log", [
        ("#id", "PK"), ("table_name", ""), ("operation", ""), ("record_id", ""), ("old_data", "JSONB"),
        ("new_data", "JSONB"), ("changed_by", ""), ("changed_at", "")
    ], c1)
    backup = d.table(1200, 500, 460, "backup_log", [
        ("#id", "PK"), ("backup_type", ""), ("file_name", ""), ("file_size_bytes", ""), ("duration_ms", ""),
        ("status", ""), ("started_at", ""), ("finished_at", "")
    ], c1)

    d.arrow((240, roles[3]), (240, users[1]))
    d.card((240, roles[3] + 18), "1", "#2F5D8A")
    d.card((240, users[1] - 18), "N", "#2F5D8A")
    d.arrow((810, apps[3]), (810, checks[1]))
    d.card((810, apps[3] + 18), "1", "#2F5D8A")
    d.card((810, checks[1] - 18), "N", "#2F5D8A")
    d.poly_arrow([(apps[2], 340), (1140, 340), (1140, 945), (down[2], 945)])
    d.card((apps[2] + 20, 326), "1", "#2F5D8A")
    d.card((down[2] + 18, 945), "N", "#2F5D8A")
    d.arrow((apps[2], 220), (audit[0], 220), color="#7B3F00", dashed=True)
    d.note(1200, 425, "триггер trg_apps_audit\n(запись INSERT/UPDATE/DELETE)", color="#7B3F00", size=21)
    d.note(1200, 840, "Примечания:\n• audit_log — триггер (SECURITY DEFINER).\n• backup_log — процедура sp_log_backup.\n"
                      "• FK: ON UPDATE CASCADE,\n  ON DELETE CASCADE / RESTRICT.\n"
                      "• 7 представлений v_* для Access и аудита.", size=21)
    d.save("er_logical.png")


def physical_diagram():
    d = Diagram(1700, 1280, "Физическая модель БД f1_db (PostgreSQL 16, Flyway V1–V4)")
    c1 = "#2E6B3E"
    roles = d.table(40, 100, 420, "roles", [("#code", "varchar(30) PK"), ("description", "varchar(200)")], c1, fs=23)
    users = d.table(40, 260, 420, "users", [
        ("#id", "integer PK IDENTITY"), ("username", "varchar(100) UNIQUE"), ("password_hash", "varchar(100)"),
        ("*role", "varchar(30) FK"), ("enabled", "boolean DEFAULT true"), ("created_at", "timestamp")
    ], c1, fs=23)
    apps = d.table(540, 100, 620, "apps", [
        ("#id", "integer PK IDENTITY"), ("name", "varchar(100) UNIQUE"), ("url", "varchar(500)"),
        ("check_interval_sec", "integer CHECK >= 30"), ("is_active", "boolean DEFAULT true"),
        ("last_status", "varchar(10) CHECK"), ("last_checked_at", "timestamp"),
        ("updated_at / created_at", "timestamp")
    ], c1, fs=23)
    checks = d.table(540, 510, 620, "health_checks", [
        ("#id", "integer PK IDENTITY"), ("*app_id", "integer FK CASCADE"), ("check_time", "timestamp"),
        ("status", "varchar(10) CHECK"), ("response_time_ms", "integer CHECK >= 0"),
        ("error_reason", "varchar(40)"), ("error_message", "text"), ("source", "varchar(50)")
    ], c1, fs=23)
    down = d.table(540, 880, 620, "downtime_periods", [
        ("#id", "integer PK IDENTITY"), ("*app_id", "integer FK CASCADE"), ("start_time", "timestamp"),
        ("end_time", "timestamp NULL"), ("reason", "varchar(255)"), ("duration_sec", "integer")
    ], c1, fs=23)
    audit = d.table(1240, 100, 420, "audit_log", [
        ("#id", "bigint PK IDENTITY"), ("table_name", "varchar(64)"), ("operation", "varchar(10)"),
        ("record_id", "bigint"), ("old_data / new_data", "jsonb"), ("changed_by", "varchar(100)"),
        ("client_addr", "inet"), ("changed_at", "timestamp")
    ], c1, fs=23)
    backup = d.table(1240, 550, 420, "backup_log", [
        ("#id", "bigint PK IDENTITY"), ("backup_type", "varchar(20)"), ("file_name", "varchar(300)"),
        ("file_size_bytes", "bigint"), ("duration_ms", "bigint"), ("status", "varchar(10)"),
        ("started_at / finished_at", "timestamp"), ("created_by", "varchar(100)")
    ], c1, fs=23)

    d.arrow((250, roles[3]), (250, users[1]))
    d.card((250, roles[3] + 18), "1", "#2E6B3E"); d.card((250, users[1] - 18), "N", "#2E6B3E")
    d.arrow((850, apps[3]), (850, checks[1]))
    d.card((850, apps[3] + 18), "1", "#2E6B3E"); d.card((850, checks[1] - 18), "N", "#2E6B3E")
    d.poly_arrow([(apps[2], 340), (1180, 340), (1180, 955), (down[2], 955)])
    d.card((apps[2] + 20, 326), "1", "#2E6B3E"); d.card((down[2] + 18, 955), "N", "#2E6B3E")

    d.note(1240, 1010, "Индексы: idx_health_app_time,\nidx_health_failures (partial),\n"
                      "idx_downtime_open (partial),\nidx_audit_table_time, idx_users_role.", size=21)
    d.note(40, 620, "Функции и триггеры:\n• calc_uptime(...) STABLE,\n  SECURITY DEFINER;\n"
                    "• sp_log_backup(...) — журнал\n  backup_log, обработка EXCEPTION;\n"
                    "• 5 триггеров: аудит apps,\n  updated_at, синхронизация\n  last_status, duration_sec,\n  защита последнего админа.", size=22)
    d.note(40, 1040, "Ограничения CHECK:\nstatus IN ('UP','DOWN','ERROR');\noperation IN ('INSERT','UPDATE',\n'DELETE'); backup_type IN\n('FULL','INCREMENTAL',\n'DIFFERENTIAL','RESTORE_TEST');\nstatus backup IN ('SUCCESS','FAILED').", size=21)
    d.save("er_physical.png")


def architecture_diagram():
    d = Diagram(1650, 1060, "Схема взаимодействия компонентов и доступа к PostgreSQL")
    d.d.rounded_rectangle([610, 360, 1050, 650], radius=16, fill="#1F4E79", outline="#14213D", width=4)
    d.d.text((640, 382), "PostgreSQL 16.4 (f1_db)", font=font(F_SANS_BOLD, 28), fill="white")
    d.d.multiline_text((640, 435),
                       "8 таблиц · 7 представлений\ncalc_uptime, sp_log_backup\n5 триггеров · индексы\nроли: owner, app, analyst,\nauditor, backup\nSSL/TLS + scram-sha-256\npg_hba.conf: hostssl",
                       font=font(F_SANS, 23), fill="white", spacing=6)

    def box(x, y, w, h, title, body, color):
        d.d.rounded_rectangle([x, y, x + w, y + h], radius=12, fill="white", outline=color, width=4)
        d.d.rounded_rectangle([x, y, x + w, y + 42], radius=12, fill=color)
        d.d.rectangle([x, y + 30, x + w, y + 42], fill=color)
        d.d.text((x + 12, y + 7), title, font=font(F_SANS_BOLD, 25), fill="white")
        if body:
            d.d.multiline_text((x + 14, y + 54), body, font=font(F_SANS, 23), fill="#1B1B1B", spacing=5)
        return (x, y, x + w, y + h)

    acc = box(40, 90, 430, 135, "MS Access (вариант 1)", "Связанные представления v_*,\nсохранённые запросы, отчёты", "#7030A0")
    odbc = box(40, 300, 430, 130, "psqlODBC / DSN", "ODBC-драйвер, роль f1_analyst,\nтолько SELECT из представлений", "#7030A0")
    d.arrow((255, acc[3]), (255, odbc[1]), color="#7030A0", label="ODBC", lfont=22)
    d.arrow((odbc[2], 365), (610, 430), color="#7030A0", label="SSL/TCP", lfont=21)

    app = box(1130, 90, 470, 135, "Spring Boot 3.5", "REST API · Basic Auth + BCrypt\n@Scheduled мониторинг OpenF1", "#1B5E20")
    pool = box(1130, 300, 470, 130, "HikariCP + pgJDBC", "параметризованные запросы,\nроль f1_app (DML + EXECUTE)", "#1B5E20")
    d.arrow((1365, app[3]), (1365, pool[1]), color="#1B5E20", label="JDBC", lfont=22)
    d.arrow((1130, 365), (1050, 430), color="#1B5E20", label="SSL/TCP", lfont=21)
    d.note(1130, 450, "Клиенты: браузер F1 UI, curl / Postman,\nвнешние API; HTTP + Basic Auth", size=22)

    fly = box(1130, 560, 470, 120, "Flyway 11 (V1–V4)", "версионирование DDL, роль f1_owner,\nтаблица flyway_schema_history", "#8A5A00")
    d.arrow((1130, 620), (1050, 560), color="#8A5A00", label="DDL", lfont=22)

    sched = box(40, 510, 420, 115, "Планировщик задач", "Windows Task Scheduler:\nF1_DB_Backup, ежедневно 02:00", "#0F5257")
    backup = box(40, 700, 500, 130, "backup_f1.ps1 + pg_dump", "pg_dump -Fc -Z 6, роль f1_backup,\nCALL sp_log_backup(...)", "#0F5257")
    restore = box(640, 820, 520, 130, "restore_test.ps1 + pg_restore", "восстановление в f1_db_restore,\nсверка строк, статус RESTORE_TEST", "#0F5257")
    d.arrow((250, sched[3]), (290, backup[1]), color="#0F5257", label="запуск", lfont=21)
    d.arrow((430, backup[1]), (710, 650), color="#0F5257", label="pg_dump / SSL", lfont=21)
    d.arrow((backup[2], 770), (780, restore[1]), color="#0F5257", label="*.dump", lfont=21)
    d.note(40, 870, "Ротация дампов: хранение 14 дней (cron).\nЛог: docs/logs/backup_runs.log, backup_task.log.", size=22)
    d.save("architecture.png")


if __name__ == "__main__":
    logical_diagram()
    physical_diagram()
    architecture_diagram()
