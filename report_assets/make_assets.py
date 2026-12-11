# -*- coding: utf-8 -*-
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pygments import highlight
from pygments.lexers import JavaLexer, SqlLexer
from pygments.formatters import ImageFormatter

OUT = Path(r"C:\pon\report_assets")
FONT = r"C:\Windows\Fonts\times.ttf"
FONT_B = r"C:\Windows\Fonts\timesbd.ttf"
MONO = r"C:\Windows\Fonts\consola.ttf"


def ttf(path, size):
    return ImageFont.truetype(path, size)


def render_code(src, name, lexer, first_line=1):
    text = "\n".join(src.splitlines())
    fmt = ImageFormatter(
        font_name="Consolas", font_size=20, line_numbers=True,
        line_pad=6, image_pad=22, style="monokai",
        line_number_start=first_line,
    )
    data = highlight(text, lexer, fmt)
    (OUT / name).write_bytes(data)
    im = Image.open(OUT / name)
    print(name, im.size)


def read_lines(path, start, end):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[start - 1:end])


def box(draw, xy, fill, outline, title, lines, title_font, body_font, radius=14):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=3)
    draw.text(((x1 + x2) / 2, y1 + 12), title, font=title_font, fill="#102a43", anchor="ma")
    y = y1 + 50
    for line in lines:
        draw.text((x1 + 16, y), line, font=body_font, fill="#243b53")
        y += 27


def arrow(draw, p1, p2, color="#486581", width=4):
    draw.line([p1, p2], fill=color, width=width)
    # arrow head
    import math
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    L = 16
    for a in (ang + 2.6, ang - 2.6):
        draw.line([p2, (p2[0] + L * math.cos(a), p2[1] + L * math.sin(a))], fill=color, width=width)


def architecture():
    W, H = 1800, 1020
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    tf, bf, sf = ttf(FONT_B, 26), ttf(FONT, 20), ttf(FONT_B, 34)
    d.text((W / 2, 20), "Архитектура сервиса мониторинга", font=sf, fill="#102a43", anchor="ma")

    box(d, (40, 110, 360, 300), "#e6f6ff", "#2f80ed", "Планировщик",
        ["@Scheduled, каждые 60 с", "выбор приложений с", "истёкшим интервалом"], tf, bf)
    box(d, (40, 400, 360, 660), "#e6f6ff", "#2f80ed", "OpenF1Service",
        ["cron-обновление", "турнирной таблицы", "OpenF1 API"], tf, bf)

    box(d, (470, 110, 840, 360), "#fff4e5", "#f2994a", "HealthCheckService",
        ["HTTP GET /actuator/health", "таймаут, 2 повтора для 429/5xx", "разбор status: UP / DOWN / ERROR",
         "запись в health_checks"], tf, bf)
    box(d, (470, 400, 840, 610), "#fff4e5", "#f2994a", "DowntimeAggregator",
        ["непрерывные интервалы", "DOWN/ERROR", "закрытие по первой проверке UP"], tf, bf)
    box(d, (470, 660, 840, 900), "#fff4e5", "#f2994a", "StatsService",
        ["uptime по времени", "пересечение периодов", "счётчики проверок"], tf, bf)

    box(d, (950, 180, 1320, 500), "#e8f5e9", "#27ae60", "MySQL 8.0",
        ["users — пользователи и роли", "apps — конфигурация", "health_checks — история",
         "downtime_periods — интервалы", "standings — турнирная таблица"], tf, bf)
    box(d, (950, 580, 1320, 900), "#f3e8ff", "#9b51e0", "REST-контроллеры",
        ["POST /api/admin/apps", "GET /api/stats/uptime", "GET /api/stats/downtimes",
         "GET /actuator/health", "Spring Security: Basic Auth"], tf, bf)
    box(d, (1440, 600, 1760, 820), "#fce7f3", "#eb5757", "Потребители",
        ["браузер (F1 UI)", "curl / Postman", "внешние API-клиенты"], tf, bf)

    arrow(d, (360, 205), (470, 205))
    arrow(d, (360, 520), (470, 500))
    arrow(d, (840, 250), (950, 280))
    arrow(d, (840, 480), (950, 380))
    arrow(d, (840, 760), (950, 720))
    arrow(d, (1320, 720), (1440, 720))
    # DB <-> stats (reverse direction)
    arrow(d, (950, 450), (840, 760))
    # vertical inside service column
    arrow(d, (655, 360), (655, 400))
    d.text((1355, 200), "SQL", font=ttf(FONT_B, 20), fill="#486581")
    d.text((860, 610), "SQL", font=ttf(FONT_B, 20), fill="#486581")
    im.save(OUT / "fig_architecture.png")
    print("fig_architecture.png", im.size)


def er():
    W, H = 1700, 1050
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    tf, bf, sf, kf = ttf(FONT_B, 24), ttf(FONT, 18), ttf(FONT_B, 32), ttf(FONT_B, 20)
    d.text((W / 2, 18), "Логическая модель базы данных", font=sf, fill="#102a43", anchor="ma")

    # apps
    box(d, (600, 90, 990, 330), "#e8f5e9", "#27ae60", "apps",
        ["PK id INT", "name VARCHAR(100) UNIQUE", "url VARCHAR(500)", "check_interval_sec INT",
         "is_active TINYINT(1)"], tf, bf)
    # users
    box(d, (70, 90, 430, 320), "#f3e8ff", "#9b51e0", "users",
        ["PK id INT", "username VARCHAR(100) UNIQUE", "password_hash VARCHAR(100)",
         "role VARCHAR(30)", "enabled TINYINT(1)"], tf, bf)
    # standings
    box(d, (1180, 90, 1600, 300), "#fff4e5", "#f2994a", "standings",
        ["PK id INT", "name VARCHAR(100)", "points INT", "number VARCHAR(10)", "team VARCHAR(100)"], tf, bf)
    # health_checks
    box(d, (330, 610, 790, 940), "#e6f6ff", "#2f80ed", "health_checks",
        ["PK id INT", "FK app_id INT → apps.id", "check_time DATETIME", "status VARCHAR(10)",
         "response_time_ms INT", "error_message TEXT", "source VARCHAR(50)"], tf, bf)
    # downtime
    box(d, (910, 610, 1380, 940), "#fce7f3", "#eb5757", "downtime_periods",
        ["PK id INT", "FK app_id INT → apps.id", "start_time DATETIME", "end_time DATETIME NULL",
         "reason VARCHAR(255)", "duration_sec INT"], tf, bf)

    arrow(d, (700, 330), (620, 610))
    arrow(d, (890, 330), (1080, 610))
    d.text((605, 455), "1", font=kf, fill="#102a43")
    d.text((560, 560), "N", font=kf, fill="#102a43")
    d.text((1030, 455), "1", font=kf, fill="#102a43")
    d.text((1090, 560), "N", font=kf, fill="#102a43")

    d.text((70, 980), "Связи: apps 1:N health_checks, apps 1:N downtime_periods; ON DELETE CASCADE",
           font=bf, fill="#486581")
    im.save(OUT / "fig_er.png")
    print("fig_er.png", im.size)


def repo_tree():
    W, H = 1500, 980
    im = Image.new("RGB", (W, H), "#0f172a")
    d = ImageDraw.Draw(im)
    f = ttf(MONO, 26)
    fb = ttf(MONO, 28)
    lines = [
        ("monitoring-service/", "#fbbf24"),
        ("├── src/main/java/com/gabbichip/f1/", "#93c5fd"),
        ("│   ├── config/        SecurityConfig, DataInitializer", "#e2e8f0"),
        ("│   ├── controller/    AdminController, F1Controller", "#e2e8f0"),
        ("│   ├── model/         App, PilotStanding", "#e2e8f0"),
        ("│   └── service/       HealthCheckService, StatsService,", "#e2e8f0"),
        ("│                      DowntimeAggregator, OpenF1Service", "#e2e8f0"),
        ("├── src/main/resources/", "#93c5fd"),
        ("│   ├── application.properties", "#e2e8f0"),
        ("│   └── static/        index.html, css/, js/", "#e2e8f0"),
        ("├── src/test/java/    14 интеграционных тестов", "#93c5fd"),
        ("├── schema.sql         DDL и начальные данные", "#93c5fd"),
        ("├── Dockerfile", "#93c5fd"),
        ("├── docker-compose.yml MySQL + приложение", "#93c5fd"),
        ("├── README.md          инструкция по запуску", "#93c5fd"),
        ("└── pom.xml            Maven, Java 17, Spring Boot 3.5", "#93c5fd"),
    ]
    y = 45
    for text, color in lines:
        d.text((50, y), text, font=(fb if y == 45 else f), fill=color)
        y += 54
    im.save(OUT / "fig_repo.png")
    print("fig_repo.png", im.size)


if __name__ == "__main__":
    render_code(read_lines(r"C:\pon\src\main\java\com\gabbichip\f1\service\HealthCheckService.java", 51, 100),
                "code_health.png", JavaLexer(), 51)
    render_code(read_lines(r"C:\pon\src\main\java\com\gabbichip\f1\service\DowntimeAggregator.java", 30, 73),
                "code_downtime.png", JavaLexer(), 30)
    render_code(read_lines(r"C:\pon\src\main\java\com\gabbichip\f1\service\StatsService.java", 33, 72),
                "code_stats.png", JavaLexer(), 33)
    render_code(read_lines(r"C:\pon\schema.sql", 18, 60),
                "code_schema.png", SqlLexer(), 18)
    architecture()
    er()
    repo_tree()
