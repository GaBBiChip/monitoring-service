# -*- coding: utf-8 -*-
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ASSETS = Path(r"C:\pon\report_assets")
OUT = Path(r"C:\pon\report_assets\body.docx")

doc = Document()

# ---------- page setup ----------
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.left_margin = Cm(3.0)
section.right_margin = Cm(1.0)
section.top_margin = Cm(2.0)
section.bottom_margin = Cm(2.0)
section.header_distance = Cm(1.25)
section.footer_distance = Cm(1.0)

# ---------- styles ----------
def set_run_font(run, size=14, bold=None, italic=None, name="Times New Roman"):
    run.font.name = name
    run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), name)


normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(14)
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)
normal.paragraph_format.first_line_indent = Cm(1.25)
normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")

h1 = doc.styles["Heading 1"]
h1.font.name = "Times New Roman"
h1.font.size = Pt(14)
h1.font.bold = True
h1.font.color.rgb = RGBColor(0, 0, 0)
h1.paragraph_format.first_line_indent = Cm(0)
h1.paragraph_format.line_spacing = 1.5
h1.paragraph_format.space_before = Pt(0)
h1.paragraph_format.space_after = Pt(0)
h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
h1.paragraph_format.keep_with_next = True

h2 = doc.styles["Heading 2"]
h2.font.name = "Times New Roman"
h2.font.size = Pt(14)
h2.font.bold = True
h2.font.color.rgb = RGBColor(0, 0, 0)
h2.paragraph_format.first_line_indent = Cm(1.25)
h2.paragraph_format.line_spacing = 1.5
h2.paragraph_format.space_before = Pt(21)
h2.paragraph_format.space_after = Pt(0)
h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h2.paragraph_format.keep_with_next = True

# ---------- helpers ----------
TOKEN = re.compile(r"(\*\*.+?\*\*)")


def add_par(text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=Cm(1.25),
            bold=False, italic=False, size=14, space_before=0, space_after=0,
            keep_with_next=False, page_break=False, line_spacing=1.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = indent
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    pf.page_break_before = page_break
    for chunk in TOKEN.split(text):
        if not chunk:
            continue
        is_bold = chunk.startswith("**") and chunk.endswith("**")
        run = p.add_run(chunk[2:-2] if is_bold else chunk)
        set_run_font(run, size=size, bold=(True if is_bold else bold), italic=italic)
    return p


def add_structural(title, page_break=True):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = page_break
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(title.upper())
    set_run_font(run, 14, bold=True)
    return p


def add_chapter(title):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = True
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Cm(1.25)
    run = p.add_run(title)
    set_run_font(run, 14, bold=True)
    return p


def add_sub(title):
    p = doc.add_paragraph(style="Heading 2")
    run = p.add_run(title)
    set_run_font(run, 14, bold=True)
    return p


def add_list(items, numbered=False):
    for i, item in enumerate(items, 1):
        prefix = f"{i}) " if numbered else "– "
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Cm(1.25)
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(prefix + item)
        set_run_font(run, 14)


def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def add_table(caption, headers, rows, widths=None, font_size=11, center_cols=()):
    cap = doc.add_paragraph()
    cap.paragraph_format.first_line_indent = Cm(0)
    cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    cap.paragraph_format.space_before = Pt(18)
    cap.paragraph_format.space_after = Pt(6)
    cap.paragraph_format.keep_with_next = True
    set_run_font(cap.add_run(caption), 12, bold=False)

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.allow_autofit = False
    if widths:
        for i, w in enumerate(widths):
            table.columns[i].width = Cm(w)

    hdr = table.rows[0]
    set_repeat_header(hdr)
    for i, text in enumerate(headers):
        cell = hdr.cells[i]
        cell.width = Cm(widths[i]) if widths else cell.width
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "D9E2F3")
        p = cell.paragraphs[0]
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        set_run_font(p.add_run(text), font_size, bold=True)

    for row_data in rows:
        row = table.add_row()
        for i, text in enumerate(row_data):
            cell = row.cells[i]
            if widths:
                cell.width = Cm(widths[i])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.alignment = (WD_ALIGN_PARAGRAPH.CENTER if i in center_cols
                                            else WD_ALIGN_PARAGRAPH.LEFT)
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(0)
            set_run_font(p.add_run(str(text)), font_size)

    after = doc.add_paragraph()
    after.paragraph_format.space_before = Pt(0)
    after.paragraph_format.space_after = Pt(0)
    after.paragraph_format.line_spacing = 1.0
    return table


def add_figure(image, caption, width_cm=15.5):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(ASSETS / image), width=Cm(width_cm))

    cp = doc.add_paragraph()
    cp.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.first_line_indent = Cm(0)
    cp.paragraph_format.space_before = Pt(0)
    cp.paragraph_format.space_after = Pt(12)
    cp.paragraph_format.line_spacing = 1.0
    cp.paragraph_format.keep_with_next = False
    set_run_font(cp.add_run(caption), 12)


def add_formula(formula, number, explanation):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    tabs = p.paragraph_format.tab_stops
    tabs.add_tab_stop(Cm(8.4), WD_TAB_ALIGNMENT.CENTER)
    tabs.add_tab_stop(Cm(17.0), WD_TAB_ALIGNMENT.RIGHT)
    set_run_font(p.add_run("\t" + formula + "\t(" + number + ")"), 14, italic=False)

    for i, line in enumerate(explanation):
        ep = doc.add_paragraph()
        ep.paragraph_format.first_line_indent = Cm(0)
        ep.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        ep.paragraph_format.space_before = Pt(0)
        ep.paragraph_format.space_after = Pt(0)
        ep.paragraph_format.line_spacing = 1.5
        if i < len(explanation) - 1:
            ep.paragraph_format.keep_with_next = True
        set_run_font(ep.add_run(line), 14)


def add_code_line(text, size=9):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(text if text else " ")
    set_run_font(run, size, name="Consolas")
    t = run._r.find(qn("w:t"))
    if t is not None:
        t.set(qn("xml:space"), "preserve")
    return p


def add_code_block(text, size=9):
    for line in text.splitlines():
        add_code_line(line, size=size)


def add_toc():
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_after = Pt(18)
    p.paragraph_format.page_break_before = True
    set_run_font(p.add_run("СОДЕРЖАНИЕ"), 14, bold=True)

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.line_spacing = 1.5
    run = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Оглавление обновляется при открытии документа."
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(placeholder)
    run._r.append(fld_end)


# =====================================================================
# СОДЕРЖАНИЕ
# =====================================================================
add_toc()

# =====================================================================
# ВВЕДЕНИЕ
# =====================================================================
add_structural("Введение")

add_par(
    "Современные информационные системы строятся из большого числа взаимосвязанных "
    "сервисов: веб-приложений, REST API, внешних интеграций и баз данных. Даже "
    "кратковременная недоступность одного из компонентов приводит к ошибкам в "
    "пользовательских сценариях, снижению доверия к сервису и прямым финансовым "
    "потерям. Поэтому задачи контроля доступности, накопления истории проверок и "
    "расчёта показателей надёжности становятся частью повседневной эксплуатации "
    "информационных систем."
)
add_par(
    "Актуальность темы обусловлена переходом организаций к непрерывной доставке "
    "изменений и микросервисной архитектуре. В таких условиях ручной контроль "
    "работоспособности внешних API неэффективен: необходимо автоматически опрашивать "
    "сервисы по расписанию, сохранять результаты, отличать отказ самого сервиса от "
    "сетевой ошибки и предоставлять статистику в машиночитаемом виде. Сервис "
    "мониторинга позволяет обнаруживать деградацию раньше пользователей и принимать "
    "решения на основе объективных метрик, а не единичных наблюдений."
)
add_par(
    "**Объектом работы** является процесс мониторинга доступности внешних "
    "информационных сервисов и API. **Предметом работы** выступают методы и "
    "программные средства сбора, хранения и агрегации метрик доступности, а также "
    "способы предоставления этих метрик через REST API."
)
add_par(
    "**Цель работы** — разработать сервис мониторинга доступности на языке Java с "
    "использованием Spring Boot и СУБД MySQL, обеспечивающий периодический опрос "
    "наблюдаемых приложений, хранение истории проверок, расчёт показателей uptime и "
    "downtime, разграничение прав доступа и документированный запуск."
)
add_par("Для достижения поставленной цели необходимо решить следующие задачи:")
add_list([
    "проанализировать предметную область, роли пользователей и бизнес-требования к сервису мониторинга;",
    "сформировать функциональные и нефункциональные требования, обосновать выбор технологий;",
    "спроектировать архитектуру приложения, структуру базы данных, контракты REST API и систему защиты;",
    "реализовать серверную часть, планировщик опроса, агрегацию периодов недоступности и клиентский интерфейс;",
    "провести функциональное и нефункциональное тестирование, развернуть приложение и подготовить документацию репозитория.",
])
add_par(
    "Для решения задач использовались Java 17 (LTS), Spring Boot 3.5, Spring Security, "
    "Spring JDBC, MySQL 8.0, Maven, встроенный планировщик Spring, Java HttpClient, "
    "HTML/CSS/JavaScript для демонстрационного интерфейса, Docker и Docker Compose для "
    "развёртывания, а также H2 и JUnit 5 для автоматизированных тестов. Среда "
    "разработки — Visual Studio Code и терминал Windows; сборка и проверка выполнялись "
    "в JDK 17.0.21 и MySQL 8.0.46."
)
add_par(
    "Практическая значимость работы состоит в том, что полученный сервис можно "
    "использовать как автономный компонент инфраструктуры: он не зависит от конкретной "
    "предметной области, поддерживает добавление произвольных HTTP-адресов через API и "
    "предоставляет статистику, пригодную для построения дашбордов и интеграций. "
    "Демонстрационные данные Formula 1 используются как публичный источник, "
    "позволяющий проверить работу с реальным внешним API."
)
add_par(
    "Отчёт состоит из введения, пяти глав, заключения, списка использованных "
    "источников и трёх приложений. В первой главе выполняется анализ предметной "
    "области и постановка задачи, во второй — проектирование системы, в третьей — "
    "реализация, в четвёртой — тестирование и развёртывание, в пятой — документирование "
    "и сопровождение проекта."
)

# =====================================================================
# ГЛАВА 1
# =====================================================================
add_chapter("Глава 1. Анализ предметной области и постановка задачи")

add_sub("1.1. Описание предметной области и обоснование выбора варианта")
add_par(
    "Предметная область работы — мониторинг доступности внешних информационных "
    "сервисов. Под доступностью понимается способность сервиса отвечать на запросы "
    "за приемлемое время и возвращать ожидаемый результат. Для HTTP-сервисов "
    "распространённым индикатором является endpoint /actuator/health, который "
    "возвращает JSON вида {\"status\":\"UP\"} или {\"status\":\"DOWN\"}. Такой формат "
    "используется в Spring Boot Actuator и удобен для автоматической обработки: "
    "достаточно проверить наличие поля status и его значение."
)
add_par(
    "В рассматриваемой системе можно выделить две основные роли. **Администратор** "
    "управляет перечнем наблюдаемых приложений: добавляет новые записи, задаёт URL и "
    "интервал проверки, просматривает состояние системы. **Пользователь API** "
    "получает статистику доступности и периоды недоступности, но не может изменять "
    "конфигурацию. Публичная часть интерфейса предназначена для демонстрации данных "
    "Formula 1 и не требует авторизации."
)
add_par("Бизнес-требования к сервису формулируются следующим образом:")
add_list([
    "сбор метрик должен выполняться автоматически и периодически, без участия оператора;",
    "перечень наблюдаемых приложений должен расширяться через API, без изменения кода и перезапуска;",
    "результат проверки должен сохраняться в базе данных вместе со временем, длительностью ответа и причиной ошибки;",
    "сервис должен различать ситуацию, когда приложение ответило статусом DOWN, и ситуацию, когда ответ не был получен;",
    "статистика должна отдаваться в формате JSON и содержать процент доступности и список интервалов недоступности;",
    "доступ к административным и статистическим методам должен разграничиваться ролями.",
])
add_par(
    "В качестве демонстрационной предметной области выбрана Formula 1: OpenF1 "
    "предоставляет открытый REST API с данными о сессиях, пилотах и результатах гонок. "
    "Это позволяет наполнить пользовательский интерфейс реальными данными и "
    "одновременно использовать сам внешний API как объект мониторинга. Выбор первого "
    "варианта практики обусловлен тем, что он в наибольшей степени соответствует "
    "задачам профессионального модуля: требует проектирования базы данных, реализации "
    "серверной логики, настройки прав доступа и документирования программного продукта."
)

add_sub("1.2. Анализ требований и составление технического задания")
add_par(
    "На основе анализа предметной области сформировано техническое задание. "
    "Функциональные требования определяют поведение системы и проверяются в ходе "
    "тестирования; их перечень приведён в таблице 1.1."
)
add_table(
    "Таблица 1.1 – Функциональные требования к сервису мониторинга",
    ["Идентификатор", "Требование", "Реализация"],
    [
        ["FR-01", "Добавление наблюдаемого приложения через API", "POST /api/admin/apps"],
        ["FR-02", "Проверка уникальности имени и валидация URL", "AdminController, AppService"],
        ["FR-03", "Периодический опрос активных приложений", "@Scheduled, HealthCheckService"],
        ["FR-04", "Индивидуальный интервал проверки для каждого приложения", "apps.check_interval_sec"],
        ["FR-05", "Разбор ответа Actuator и статусов UP/DOWN/ERROR", "extractStatus, classifyError"],
        ["FR-06", "Сохранение истории проверок", "Таблица health_checks"],
        ["FR-07", "Агрегация непрерывных периодов недоступности", "DowntimeAggregator"],
        ["FR-08", "Расчёт uptime за произвольный период", "GET /api/stats/uptime"],
        ["FR-09", "Выдача периодов недоступности", "GET /api/stats/downtimes"],
        ["FR-10", "Разграничение прав по ролям ADMIN и API", "Spring Security, Basic Auth"],
        ["FR-11", "Публичная отдача турнирной таблицы и результатов гонки", "GET /api/standings, /api/last-race"],
        ["FR-12", "Единый формат ошибок API", "ApiExceptionHandler"],
    ],
    widths=[2.3, 8.2, 6.0],
)
add_par(
    "Нефункциональные требования определяют ограничения на технологический стек, "
    "производительность, надёжность и сопровождение. Они приведены в таблице 1.2. "
    "Совокупность требований FR-01–FR-12 и NFR-01–NFR-08 образует основу для "
    "проектирования и приёмочной проверки."
)
add_table(
    "Таблица 1.2 – Нефункциональные требования",
    ["Идентификатор", "Требование", "Значение / ограничение"],
    [
        ["NFR-01", "Язык и платформа", "Java 17 или выше"],
        ["NFR-02", "Фреймворк", "Spring Boot 3.x"],
        ["NFR-03", "СУБД", "MySQL 8.x"],
        ["NFR-04", "Сборка", "Maven"],
        ["NFR-05", "Периодичность опроса", "не реже одного раза в 5 минут, настраиваемая"],
        ["NFR-06", "Время ответа API статистики", "не более 2 секунд на демонстрационном объёме"],
        ["NFR-07", "Хранение паролей", "BCrypt, без открытого текста"],
        ["NFR-08", "Документирование", "README.md и schema.sql в репозитории"],
    ],
    widths=[2.3, 7.2, 7.0],
)
add_par(
    "Ключевым сценарием является обработка отказов. Если целевой сервис вернул "
    "HTTP 500, 503 или 429, это означает, что сервис доступен на сетевом уровне, но "
    "сообщает о своей недоступности; такая проверка классифицируется как DOWN. Если "
    "соединение не установлено, истёк таймаут или получен неожиданный ответ, "
    "фиксируется ERROR. Оба состояния считаются недоступностью при расчёте uptime, "
    "но различаются по причине, что важно для диагностики."
)
add_par(
    "Дополнительно определены ограничения по входным данным: имя приложения не должно "
    "превышать 100 символов, URL — 500 символов, интервал проверки — от 30 секунд. "
    "Период статистики задаётся в формате ISO 8601 (например, 2026-12-08T00:00:00), "
    "причём значение from должно быть строго меньше to. Нарушение этих правил "
    "возвращает HTTP 400 с понятным сообщением."
)

add_sub("1.3. Обзор и выбор технологий")
add_par(
    "Для хранения данных выбрана реляционная СУБД MySQL 8.0. Она обеспечивает "
    "транзакции ACID, поддержку внешних ключей, индексов и оконных функций, имеет "
    "бесплатную редакцию Community и хорошо документирована. Сравнение с PostgreSQL "
    "приведено в таблице 1.3; окончательный выбор сделан в пользу MySQL из-за "
    "простоты развёртывания в учебной среде и наличия установленного экземпляра."
)
add_table(
    "Таблица 1.3 – Сравнение MySQL и PostgreSQL для задачи мониторинга",
    ["Критерий", "MySQL 8.0", "PostgreSQL 16"],
    [
        ["Транзакции и внешние ключи", "Поддерживаются", "Поддерживаются"],
        ["Индексы по составным полям", "Поддерживаются", "Поддерживаются"],
        ["JSON-функции", "Развиты", "Развиты"],
        ["Простота установки", "Высокая", "Средняя"],
        ["Распространённость в учебной среде", "Высокая", "Средняя"],
        ["Выбор для проекта", "Выбрана", "Не выбрана"],
    ],
    widths=[5.8, 5.2, 5.2],
    center_cols=(1, 2),
)
add_par(
    "Java 17 является долгосрочной версией с современным синтаксисом, "
    "производительным сборщиком мусора и широкой поддержкой библиотек. Spring Boot "
    "3.5 выбран как зрелый фреймворк, который предоставляет встроенный веб-сервер, "
    "механизм планировщика, Spring Security, Actuator и удобную конфигурацию через "
    "application.properties. Использование Spring JDBC, а не JPA/Hibernate, "
    "обусловлено небольшим числом сущностей и необходимостью явно контролировать "
    "SQL-запросы, особенно при агрегации интервалов и расчёте статистики."
)
add_par(
    "Планировщик реализован средствами Spring (@Scheduled). Он просыпается каждую "
    "минуту и проверяет, истёк ли индивидуальный интервал у каждого приложения. Такой "
    "подход проще отдельного cron-демона и не требует внешних зависимостей. Для "
    "HTTP-опроса используется Java HttpClient с таймаутом и повторными попытками при "
    "кодах 429 и 5xx. Сборка выполняется Maven, что обеспечивает воспроизводимость "
    "зависимостей и интеграцию с CI."
)
add_par(
    "Для тестирования применяются JUnit 5, Spring Boot Test и H2 в режиме MySQL. "
    "H2 позволяет запускать интеграционные тесты без внешней СУБД, а профиль "
    "test содержит собственные schema.sql и data.sql. Docker и Docker Compose "
    "используются для быстрого развёртывания MySQL и приложения в изолированных "
    "контейнерах. Демонстрационный интерфейс реализован на HTML, CSS и чистом "
    "JavaScript, без сборщика, чтобы не усложнять проект."
)
add_par(
    "Таким образом, выбранный стек полностью покрывает требования варианта 1: "
    "Java 17+, Spring Boot, MySQL, Maven, cron-подобный сбор метрик, REST API и "
    "хранение учётных данных в базе. Технологии хорошо сочетаются между собой и "
    "позволяют реализовать как серверную, так и клиентскую часть в рамках одного "
    "Maven-проекта."
)

# =====================================================================
# ГЛАВА 2
# =====================================================================
add_chapter("Глава 2. Проектирование системы")

add_sub("2.1. Архитектура приложения")
add_par(
    "Сервис построен по многослойной архитектуре. Верхний слой образуют "
    "REST-контроллеры и статический веб-интерфейс; средний слой — сервисы, "
    "реализующие бизнес-логику; нижний слой — доступ к данным через JdbcTemplate и "
    "сама база MySQL. Такое разделение упрощает тестирование: контроллеры отвечают "
    "за HTTP-контракт, сервисы — за правила обработки, а SQL сосредоточен в "
    "ограниченном числе классов."
)
add_par(
    "Схема взаимодействия компонентов приведена на рисунке 2.1. Планировщик "
    "периодически передаёт управление HealthCheckService, который опрашивает "
    "приложения и записывает результаты в health_checks. После каждой проверки "
    "DowntimeAggregator пересчитывает периоды недоступности. StatsService читает "
    "агрегированные периоды и историю проверок, а контроллеры отдают статистику "
    "клиентам. OpenF1Service работает независимо и обновляет только турнирную таблицу."
)
add_figure("fig_architecture.png", "Рисунок 2.1 – Архитектура сервиса мониторинга", 16.4)
add_par(
    "Компонент HealthCheckService отвечает за сетевой опрос и классификацию "
    "результата. Он получает список активных приложений, проверяет время последней "
    "проверки и пропускает те приложения, у которых интервал ещё не истёк. Для "
    "каждого приложения выполняется GET-запрос, измеряется время ответа, разбирается "
    "поле status и формируется запись со статусом UP, DOWN или ERROR."
)
add_par(
    "DowntimeAggregator предназначен для преобразования потока проверок в "
    "непрерывные интервалы. Если несколько проверок подряд завершились неудачно, они "
    "объединяются в один период; период закрывается временем первой успешной проверки. "
    "Если успешной проверки после ошибки ещё не было, end_time остаётся пустым, а при "
    "чтении статистики такой период считается продолжающимся. Метод идемпотентен: "
    "старые периоды удаляются и строятся заново в одной транзакции."
)
add_par(
    "StatsService выполняет два вида расчётов. Во-первых, он вычисляет процент "
    "доступности по времени: из общего интервала вычитается суммарная длительность "
    "пересекающихся периодов недоступности. Во-вторых, он возвращает счётчики проверок "
    "UP, DOWN и ERROR, что позволяет оценить частоту отказов. Для незакрытых периодов "
    "время окончания принимается равным текущему моменту."
)
add_par(
    "Слой хранения данных включает пять таблиц. Таблица users хранит пользователей и "
    "роли, apps — конфигурацию наблюдаемых приложений, health_checks — историю "
    "проверок, downtime_periods — агрегированные интервалы, standings — турнирную "
    "таблицу. Логическая модель базы данных показана на рисунке 2.2."
)
add_figure("fig_er.png", "Рисунок 2.2 – Логическая модель базы данных", 15.6)
add_par(
    "Таблица apps содержит уникальное имя, URL, интервал проверки и признак "
    "активности. Таблица health_checks связана с apps внешним ключом и хранит время "
    "проверки, статус, время ответа, сообщение об ошибке и источник записи. "
    "Таблица downtime_periods также ссылается на apps и хранит начало, окончание, "
    "причину и длительность периода. Каскадное удаление обеспечивает согласованность "
    "при удалении приложения."
)
add_table(
    "Таблица 2.1 – Назначение и структура основных таблиц",
    ["Таблица", "Назначение", "Ключевые поля"],
    [
        ["users", "Учётные записи и роли", "username, password_hash, role, enabled"],
        ["apps", "Наблюдаемые приложения", "name, url, check_interval_sec, is_active"],
        ["health_checks", "История проверок", "app_id, check_time, status, response_time_ms"],
        ["downtime_periods", "Периоды недоступности", "app_id, start_time, end_time, reason"],
        ["standings", "Турнирная таблица", "name, points, number, team"],
    ],
    widths=[3.6, 6.0, 6.9],
)
add_par(
    "Для ускорения выборок созданы составные индексы. Индекс idx_health_app_time "
    "покрывает фильтрацию по приложению и диапазону времени; idx_health_status "
    "ускоряет подсчёт статусов; idx_downtime_app и idx_downtime_time используются при "
    "поиске пересекающихся интервалов. Перечень индексов приведён в таблице 2.2."
)
add_table(
    "Таблица 2.2 – Индексы базы данных",
    ["Индекс", "Таблица", "Поля", "Назначение"],
    [
        ["idx_health_app_time", "health_checks", "app_id, check_time", "История по приложению и периоду"],
        ["idx_health_status", "health_checks", "status", "Подсчёт UP/DOWN/ERROR"],
        ["idx_downtime_app", "downtime_periods", "app_id", "Периоды приложения"],
        ["idx_downtime_time", "downtime_periods", "start_time, end_time", "Пересечение интервалов"],
    ],
    widths=[4.4, 3.6, 4.2, 4.3],
)

add_sub("2.2. Проектирование интерфейсов")
add_par(
    "Взаимодействие с системой построено на принципах REST: ресурсы адресуются "
    "URI, операции выражаются HTTP-методами, состояние передаётся в JSON, а сервер "
    "не хранит сессию. Основные эндпоинты перечислены в таблице 2.3. Обязательные "
    "методы варианта 1 — добавление приложения и получение статистики — дополнены "
    "вспомогательными методами для просмотра списка приложений и публичных данных."
)
add_table(
    "Таблица 2.3 – Спецификация REST API",
    ["Метод", "Путь", "Доступ", "Назначение"],
    [
        ["POST", "/api/admin/apps", "ADMIN", "Добавить наблюдаемое приложение"],
        ["GET", "/api/admin/apps", "ADMIN", "Список приложений"],
        ["GET", "/api/stats/uptime", "ADMIN, API", "Процент доступности за период"],
        ["GET", "/api/stats/downtimes", "ADMIN, API", "Периоды недоступности"],
        ["GET", "/actuator/health", "публичный", "Состояние самого сервиса"],
        ["GET", "/api/standings", "публичный", "Турнирная таблица"],
        ["GET", "/api/last-race", "публичный", "Результаты последней гонки"],
    ],
    widths=[2.0, 5.3, 3.2, 6.0],
)
add_par(
    "Метод POST /api/admin/apps принимает JSON с полями name, url и "
    "checkIntervalSec. Поле name обязательно и должно быть уникальным, url должен "
    "начинаться с http:// или https://, интервал — быть не меньше 30 секунд. При "
    "успешном создании возвращается HTTP 201 и объект приложения с присвоенным "
    "идентификатором. Пример запроса и ответа приведён ниже."
)
add_par(
    "**Запрос:** POST /api/admin/apps с телом "
    "{\"name\":\"F1 Monitoring Service\",\"url\":\"http://localhost:8080/actuator/health\","
    "\"checkIntervalSec\":60}. **Ответ:** HTTP 201, "
    "{\"status\":\"success\",\"app\":{\"id\":3,\"name\":\"F1 Monitoring Service\","
    "\"url\":\"http://localhost:8080/actuator/health\",\"checkIntervalSec\":60,"
    "\"active\":true}}."
)
add_par(
    "Метод GET /api/stats/uptime принимает обязательные параметры from и to в "
    "формате ISO 8601 и необязательный appId. Ответ содержит исходный период, длину "
    "окна в секундах, суммарное время недоступности, процент доступности по времени, "
    "процент успешных проверок и счётчики статусов. Пример ответа для приложения "
    "OpenF1 API за три дня:"
)
add_par(
    "{\"total_checks\":864,\"window_seconds\":259200,\"uptime_percent\":99.33,"
    "\"checks_uptime_percent\":99.31,\"from\":\"2026-12-08T00:00\","
    "\"to\":\"2026-12-11T00:00\",\"down_count\":5,\"up_count\":858,"
    "\"error_count\":1,\"downtime_seconds\":1740}.",
    indent=Cm(0), size=12,
)
add_par(
    "Метод GET /api/stats/downtimes возвращает массив периодов, пересекающихся с "
    "запрошенным интервалом. Каждый элемент содержит start_time, end_time, reason, "
    "duration_sec, app_name и признак ongoing. Если период ещё не закрыт, end_time "
    "равен null, а duration_sec рассчитывается до текущего момента. Формат ответа "
    "показан в приложении Б."
)
add_par(
    "Для совместимости с Spring Boot Actuator собственный health-endpoint сервиса "
    "возвращает объект с полем status и вложенным components. Значение status равно "
    "UP, если приложение и база данных доступны, и DOWN в противном случае. Такой "
    "формат позволяет использовать сервис как цель для другого мониторинга и "
    "соответствует требованию варианта 1."
)

add_sub("2.3. Проектирование системы защиты")
add_par(
    "Система защиты строится на нескольких уровнях. На уровне базы данных пароли "
    "хранятся только в виде BCrypt-хэшей; открытый пароль существует лишь в момент "
    "создания учётной записи и не записывается в журналы. На уровне приложения "
    "используется stateless-аутентификация по Basic Auth: клиент передаёт заголовок "
    "Authorization с парой логин/пароль, сервер проверяет её по таблице users и "
    "создаёт SecurityContext только на время запроса."
)
add_par(
    "Роли ADMIN и API разграничивают доступ к методам. Администратор может "
    "управлять приложениями и просматривать метрики Actuator; пользователь API "
    "имеет доступ только к статистике. Публичные методы не требуют авторизации. "
    "Матрица доступа приведена в таблице 2.4."
)
add_table(
    "Таблица 2.4 – Матрица доступа к эндпоинтам",
    ["Ресурс", "Публичный", "API", "ADMIN"],
    [
        ["/api/standings", "Да", "Да", "Да"],
        ["/api/stats/**", "Нет", "Да", "Да"],
        ["/api/admin/**", "Нет", "Нет", "Да"],
        ["/actuator/health", "Да", "Да", "Да"],
        ["/actuator/metrics", "Нет", "Нет", "Да"],
    ],
    widths=[6.4, 3.2, 3.2, 3.2],
    center_cols=(1, 2, 3),
)
add_par(
    "Пароли по умолчанию задаются переменными окружения ADMIN_PASSWORD и "
    "API_PASSWORD и хэшируются при первом запуске. В production значения по умолчанию "
    "должны быть заменены; в README указано, что пароль admin123 и api123 предназначены "
    "только для локальной демонстрации. CSRF-защита отключена, поскольку API не "
    "использует cookie и сессии, а все изменяющие операции выполняются с "
    "аутентификацией. Для промышленной эксплуатации рекомендуется HTTPS, JWT или "
    "OAuth 2.0, ограничение частоты запросов и аудит действий администратора."
)
add_par(
    "Дополнительно ограничен доступ к Actuator: health и info открыты, а metrics "
    "требует роли ADMIN. Это снижает риск раскрытия внутренних метрик и конфигурации. "
    "Ошибки базы данных не возвращают клиенту текст SQL-исключения: обработчик "
    "ApiExceptionHandler выдаёт общее сообщение и HTTP 503, а подробности пишутся в "
    "журнал приложения."
)

# =====================================================================
# ГЛАВА 3
# =====================================================================
add_chapter("Глава 3. Реализация")

add_sub("3.1. Разработка серверной части и базы данных")
add_par(
    "База данных создаётся скриптом schema.sql, который входит в репозиторий. Скрипт "
    "идемпотентен: таблицы создаются с IF NOT EXISTS, индексы объявлены внутри "
    "CREATE TABLE, а начальные приложения добавляются через INSERT ... ON DUPLICATE "
    "KEY UPDATE. Это позволяет применять скрипт повторно при развёртывании и в тестах. "
    "Фрагмент DDL приведён в приложении А."
)
add_par(
    "Доступ к данным реализован через JdbcTemplate. Для приложений используется класс "
    "AppService, который выполняет выборку активных записей, вставку, переключение "
    "признака активности и получение времени последней проверки. Для статистики "
    "применяются SQL-запросы с агрегатными функциями и параметрами, что исключает "
    "конкатенацию пользовательских значений и снижает риск SQL-инъекций."
)
add_par(
    "Планировщик HealthCheckService просыпается каждую минуту и проверяет, истёк ли "
    "индивидуальный интервал у каждого активного приложения. Если интервал не истёк, "
    "приложение пропускается; иначе выполняется проверка. Такой алгоритм позволяет "
    "одновременно обслуживать приложения с разной частотой опроса и не создавать "
    "отдельный поток для каждого. Фрагмент реализации показан на рисунке 3.1."
)
add_figure("code_health.png", "Рисунок 3.1 – Планировщик и обработка одной проверки", 15.6)
add_par(
    "HTTP-запрос выполняется через общий HttpClient с таймаутом соединения 10 секунд и "
    "таймаутом чтения, задаваемым свойством app.monitoring.request-timeout-sec. При "
    "кодах 429 и 5xx выполняются до двух повторных попыток с задержкой; остальные "
    "ошибочные коды сразу классифицируются. Ответ 2xx передаётся в extractStatus, "
    "который разбирает JSON и возвращает UP, DOWN или ERROR. Если тело не является "
    "JSON-объектом, успешный HTTP-код считается признаком доступности."
)
add_par(
    "Классификация ошибок отделена от разбора тела ответа. Если сервис ответил "
    "HTTP 500, 503 или 429, формируется статус DOWN с сообщением HTTP <код>. Если "
    "произошёл таймаут, отказ соединения или иная сетевая ошибка, формируется ERROR с "
    "текстом исключения. Неизвестное значение поля status также приводит к ERROR. "
    "Такое разделение позволяет в статистике отличить отказ приложения от проблемы "
    "канала связи."
)
add_table(
    "Таблица 3.1 – Правила классификации результатов проверки",
    ["Ситуация", "Статус", "Причина в БД"],
    [
        ["HTTP 200, status=UP", "UP", "null"],
        ["HTTP 200, status=DOWN или OUT_OF_SERVICE", "DOWN", "Сервис вернул status=DOWN"],
        ["HTTP 429, 500, 502, 503", "DOWN", "HTTP <код>"],
        ["Таймаут, отказ соединения", "ERROR", "Текст сетевого исключения"],
        ["HTTP 200, неизвестный status", "ERROR", "Неизвестное значение status"],
    ],
    widths=[6.2, 2.4, 7.8],
    center_cols=(1,),
)
add_par(
    "После каждой проверки вызывается DowntimeAggregator. Он читает все проверки "
    "приложения в хронологическом порядке, удаляет старые периоды и строит новые. "
    "Началом периода считается первая неудачная проверка, окончанием — первая "
    "успешная. Если неудачные проверки идут подряд, период не разрывается. "
    "Реализация метода приведена на рисунке 3.2."
)
add_figure("code_downtime.png", "Рисунок 3.2 – Агрегация периодов недоступности", 15.6)
add_par(
    "Метод aggregateForApp помечен @Transactional, поэтому удаление и вставка "
    "периодов выполняются атомарно. Это важно при параллельных запросах статистики: "
    "читатель не увидит состояние, в котором старые периоды уже удалены, а новые ещё "
    "не добавлены. Для незакрытого периода duration_sec остаётся null, а фактическая "
    "длительность вычисляется при чтении."
)
add_par(
    "OpenF1Service отвечает за обновление турнирной таблицы и результатов гонки. Он "
    "не пишет health_checks, чтобы не дублировать ответственность HealthCheckService. "
    "Обновление выполняется по расписанию и вручную через POST /api/update; данные "
    "записываются в таблицу standings в одной транзакции, после чего кэш очищается. "
    "Для внешних запросов используется отдельный HttpClient с таймаутом 30 секунд и "
    "повторными попытками при 429/5xx."
)

add_sub("3.2. Разработка клиентской части и API")
add_par(
    "Контроллеры разделены по назначению. AdminController обслуживает административные "
    "операции, F1Controller — публичные данные и статистику. Оба контроллера "
    "возвращают JSON и используют единый обработчик ошибок. Валидация входных данных "
    "выполняется как в контроллере, так и в сервисах, чтобы правила соблюдались при "
    "любом способе вызова."
)
add_par(
    "Процент доступности рассчитывается по формуле, заданной в варианте 1:"
)
add_formula(
    "U = (Tобщ − Tнедост) / Tобщ × 100 %",
    "3.1",
    [
        "где U — процент доступности за период;",
        "Tобщ — длительность запрошенного интервала в секундах;",
        "Tнедост — суммарная длительность пересекающихся периодов недоступности.",
    ],
)
add_par(
    "Периоды недоступности обрезаются границами запроса: если период начался раньше "
    "from, его начало заменяется на from; если закончился позже to, окончание "
    "заменяется на to. Для незакрытого периода окончанием считается текущий момент. "
    "Суммирование выполняется только для положительных пересечений, что исключает "
    "отрицательные вклады. Дополнительно рассчитывается checks_uptime_percent — "
    "отношение числа успешных проверок к общему числу проверок; этот показатель "
    "удобен для экспресс-анализа, но не заменяет расчёт по времени."
)
add_par(
    "Фрагмент StatsService с расчётом uptime и выборкой периодов показан на "
    "рисунке 3.3. Значения округляются до двух знаков после запятой, чтобы JSON "
    "оставался компактным и предсказуемым для клиентов."
)
add_figure("code_stats.png", "Рисунок 3.3 – Расчёт uptime и periods недоступности", 15.6)
add_par(
    "Клиентская часть включает страницу index.html, таблицу стилей и скрипт "
    "script.js. Страница загружает турнирную таблицу и результаты последней гонки, "
    "позволяет рассчитать вероятность чемпионства по имени пилота и корректно "
    "обрабатывает пустые ответы и сетевые ошибки. Интерфейс не является обязательным "
    "для варианта 1, но демонстрирует работу сервиса с реальными данными и повышает "
    "наглядность проекта. Внешний вид страницы приведён на рисунке 3.4."
)
add_figure("ui_top.png", "Рисунок 3.4 – Главная страница демонстрационного интерфейса", 15.8)
add_par(
    "Все запросы статистики защищены Basic Auth. Пример проверки через curl: "
    "curl -u api:api123 \"http://localhost:8080/api/stats/uptime?from=2026-12-08T00:00:00"
    "&to=2026-12-11T00:00:00&appId=1\". При отсутствии заголовка сервер возвращает "
    "401, при недостаточной роли — 403. Единый формат ошибок позволяет клиенту "
    "разбирать поле message без анализа HTML-страницы."
)

add_sub("3.3. Рефакторинг и интеграция")
add_par(
    "Проект собирается Maven. В pom.xml зафиксированы Java 17, Spring Boot 3.5, "
    "зависимости spring-boot-starter-web, spring-boot-starter-security, "
    "spring-boot-starter-actuator, spring-boot-starter-jdbc, mysql-connector-j, gson, "
    "а также тестовые зависимости H2, spring-boot-starter-test и spring-security-test. "
    "Плагин spring-boot-maven-plugin формирует исполняемый jar, который запускается "
    "командой java -jar."
)
add_par(
    "Конфигурация вынесена в application.properties. URL базы, логин и пароль могут "
    "переопределяться переменными SPRING_DATASOURCE_URL, SPRING_DATASOURCE_USERNAME и "
    "SPRING_DATASOURCE_PASSWORD; пароли пользователей — ADMIN_PASSWORD и API_PASSWORD; "
    "порт — SERVER_PORT. В тестах используется отдельный профиль с H2 и отключённым "
    "планировщиком, что делает запуск тестов независимым от внешней инфраструктуры."
)
add_par(
    "В ходе рефакторинга устранено дублирование ответственности: раньше проверки "
    "писали и HealthCheckService, и OpenF1Service, причём второй не указывал app_id. "
    "Теперь единственным источником записей health_checks является "
    "HealthCheckService, а OpenF1Service обновляет только standings. Общий HttpClient "
    "вынесен в поля сервисов, что снижает расход ресурсов; для агрегации используется "
    "транзакционный шаблон; ошибки API приводятся к единому формату."
)
add_table(
    "Таблица 3.2 – Основные результаты рефакторинга",
    ["Проблема", "Решение"],
    [
        ["Дублирование записей health_checks", "Единый источник — HealthCheckService"],
        ["Отсутствие app_id при вставке", "Проверка всегда привязана к приложению"],
        ["Склеивание всех ошибок в один период", "Непрерывные интервалы и закрытие по UP"],
        ["ClassCastException при чтении дат", "Единый преобразователь LocalDateTime/Timestamp"],
        ["Пароли в памяти", "Таблица users, BCrypt, роли ADMIN/API"],
        ["Тесты требовали MySQL", "H2-профиль и 14 автоматических тестов"],
    ],
    widths=[7.0, 9.4],
)
add_par(
    "Интеграция компонентов проверена сборкой mvn clean package и запуском jar на "
    "реальной MySQL. Приложение стартует, применяет схему через schema.sql, создаёт "
    "учётные записи и начинает обслуживать запросы. Dockerfile и docker-compose.yml "
    "позволяют поднять MySQL и сервис одной командой; схема монтируется в контейнер "
    "только для чтения, а пароли передаются через переменные окружения."
)

# =====================================================================
# ГЛАВА 4
# =====================================================================
add_chapter("Глава 4. Тестирование и развертывание")

add_sub("4.1. Тестирование")
add_par(
    "Тестирование проводилось на трёх уровнях. Модульные тесты проверяют отдельные "
    "сервисы и расчёты, интеграционные — взаимодействие контроллеров, безопасности и "
    "базы данных, ручные сценарии — поведение развёрнутого приложения на реальной "
    "MySQL. Для автоматических тестов используется H2 с режимом совместимости MySQL, "
    "собственные schema.sql и data.sql и отключённый планировщик."
)
add_par(
    "Набор тестов включает 14 проверок. Классы и их назначение приведены в "
    "таблице 4.1. Тесты ApiSecurityTest проверяют коды 401/403 и доступ по ролям, "
    "AppServiceTest — создание и переключение приложений, DowntimeAggregatorTest — "
    "склейку интервалов и закрытие по UP, StatsServiceTest — формулу uptime и "
    "пересечение периодов, StandingsServiceTest — расчёт вероятности и обработку "
    "отсутствующего пилота."
)
add_table(
    "Таблица 4.1 – Автоматизированные тесты",
    ["Класс", "Что проверяет", "Тестов"],
    [
        ["ApiSecurityTest", "Basic Auth, роли, коды 401/403, доступ к статистике", "4"],
        ["AppServiceTest", "Создание приложения, переключение активности", "2"],
        ["DowntimeAggregatorTest", "Непрерывные интервалы, закрытие по UP", "2"],
        ["StatsServiceTest", "Формула uptime, пересечение периодов", "3"],
        ["StandingsServiceTest", "Вероятность чемпионства, отсутствующий пилот", "3"],
    ],
    widths=[4.6, 10.2, 2.2],
    center_cols=(2,),
)
add_par(
    "Запуск mvn test завершается успешно: 14 тестов, 0 ошибок, 0 пропусков. "
    "Результат выполнения показан на рисунке 4.1. Отдельно выполнена сборка "
    "mvn clean package, которая подтвердила корректность компиляции и упаковки jar."
)
add_figure("fig_tests.png", "Рисунок 4.1 – Результат выполнения автоматических тестов", 15.0)
add_par(
    "Функциональное тестирование развёрнутого приложения включало проверку "
    "аутентификации, создания приложения, обработки дубликатов и получения "
    "статистики. Сценарии и фактические результаты приведены в таблице 4.2. Все "
    "сценарии завершились ожидаемым кодом и структурой JSON."
)
add_table(
    "Таблица 4.2 – Функциональные сценарии",
    ["Сценарий", "Ожидаемый результат", "Фактический результат"],
    [
        ["GET /api/stats/uptime без авторизации", "401 Unauthorized", "401"],
        ["GET /api/stats/uptime с ролью API", "200 и JSON статистики", "200"],
        ["POST /api/admin/apps с ролью API", "403 Forbidden", "403"],
        ["POST /api/admin/apps с ролью ADMIN", "201 Created", "201"],
        ["Повторное создание приложения", "409 Conflict", "409"],
        ["Некорректный JSON", "400 Bad Request", "400"],
        ["Период from > to", "400 и сообщение об ошибке", "400"],
        ["GET /api/standings", "200 и массив пилотов", "200"],
    ],
    widths=[7.0, 5.4, 4.6],
)
add_par(
    "Нефункциональное тестирование было направлено на обработку отказов. Проверены "
    "четыре ситуации: целевой сервис вернул HTTP 503; соединение отклонено; сервис "
    "ответил неизвестным статусом; после периода ошибок пришла успешная проверка. "
    "В первых трёх случаях в health_checks появились записи DOWN или ERROR с "
    "причиной, в четвёртом — период был закрыт временем успешной проверки. Для "
    "незакрытого периода API возвращает end_time = null и ongoing = true."
)
add_table(
    "Таблица 4.3 – Проверка обработки отказов",
    ["Ситуация", "Ожидаемая реакция", "Результат"],
    [
        ["HTTP 503 от целевого сервиса", "DOWN, причина HTTP 503", "Подтверждено"],
        ["Отказ соединения", "ERROR, текст исключения", "Подтверждено"],
        ["Таймаут запроса", "ERROR, причина timeout", "Подтверждено"],
        ["status=DOWN в теле 200", "DOWN, причина status=DOWN", "Подтверждено"],
        ["Восстановление после ошибок", "Закрытие периода по UP", "Подтверждено"],
    ],
    widths=[6.4, 7.2, 3.4],
)
add_par(
    "Юзабилити API оценивалось по понятности имён полей и предсказуемости кодов "
    "ответа. Поля window_seconds, downtime_seconds, uptime_percent и checks_uptime_percent "
    "однозначно описывают смысл значений; даты передаются в ISO 8601; ошибки содержат "
    "поле message на русском языке. Для повторного анализа сохранены примеры "
    "JSON-ответов в приложении Б."
)

add_sub("4.2. Развертывание")
add_par(
    "Для запуска необходимы JDK 17 или выше, Maven 3.9 или выше и MySQL 8.0. "
    "Дополнительно может использоваться Docker Desktop с Docker Compose. Проверка "
    "окружения выполняется командами java -version, mvn -version и mysql --version. "
    "Версии, использованные при разработке: Java 17.0.21, Maven 3.9, MySQL 8.0.46."
)
add_par("Последовательность локального развёртывания приведена в таблице 4.4.")
add_table(
    "Таблица 4.4 – Команды локального развёртывания",
    ["Шаг", "Команда / действие"],
    [
        ["1. Создать базу", "CREATE DATABASE f1_db CHARACTER SET utf8mb4;"],
        ["2. Применить схему", "mysql -uroot -p f1_db < schema.sql"],
        ["3. Задать параметры", "SPRING_DATASOURCE_URL, USERNAME, PASSWORD"],
        ["4. Собрать проект", "mvn clean package"],
        ["5. Запустить", "java -jar target/devops-f1-1.0.jar"],
        ["6. Проверить", "curl http://localhost:8080/actuator/health"],
    ],
    widths=[4.4, 12.0],
)
add_par(
    "При запуске приложение создаёт учётные записи admin и api, если их ещё нет, и "
    "начинает опрос активных приложений. Проверка работоспособности выполняется через "
    "actuator/health, после чего можно открыть главную страницу и убедиться, что "
    "турнирная таблица загружается. Для ручного обновления standings используется "
    "POST /api/update с учётными данными администратора."
)
add_par(
    "Альтернативный способ — docker compose up --build. Compose поднимает MySQL, "
    "ожидает его готовности, применяет schema.sql и запускает приложение. Порт 8080 "
    "пробрасывается на хост; данные MySQL хранятся в именованном томе. Для остановки "
    "используется docker compose down, для удаления данных — docker compose down -v. "
    "Перед повторным запуском с изменённой схемой том следует удалить, иначе старые "
    "таблицы сохранятся."
)
add_par(
    "Тестирование в «продакшене» выполнялось на реальной MySQL 8.0.46 с демонстрационными "
    "данными за три дня. Сервис успешно опросил OpenF1, заполнил таблицу standings, "
    "сохранил 4320 проверок и рассчитал uptime 99,33 % для приложения OpenF1 API. "
    "Проверены коды 200, 201, 400, 401, 403, 409 и 503, а также корректная работа "
    "страницы в браузере. Главная страница развёрнутого приложения показана на "
    "рисунке 4.2."
)
add_figure("ui_top.png", "Рисунок 4.2 – Главная страница с турнирной таблицей", 15.8)
add_par(
    "Для сопровождения предусмотрены журналы приложения, которые пишутся в стандартный "
    "поток и содержат статус каждой проверки. Резервное копирование базы выполняется "
    "командой mysqldump, восстановление — командой mysql. Поскольку сервис хранит "
    "историю проверок, перед обновлением схемы рекомендуется делать дамп и проверять "
    "его на тестовой базе."
)

# =====================================================================
# ГЛАВА 5
# =====================================================================
add_chapter("Глава 5. Документирование и сопровождение")

add_sub("5.1. Структура репозитория")
add_par(
    "Проект размещён в репозитории GitHub по адресу "
    "https://github.com/GaBBiChip/monitoring-service. Структура каталогов "
    "соответствует стандартной раскладке Maven: исходный код — в src/main/java, "
    "ресурсы — в src/main/resources, тесты — в src/test. Корень содержит schema.sql, "
    "README.md, pom.xml, Dockerfile, docker-compose.yml, .gitignore и .dockerignore."
)
add_figure("fig_repo.png", "Рисунок 5.1 – Структура репозитория", 14.8)
add_par(
    "Каталог config содержит SecurityConfig, DatabaseUserDetailsService, "
    "DataInitializer и SchedulingConfig. Контроллеры AdminController и F1Controller "
    "образуют API, сервисы HealthCheckService, DowntimeAggregator, StatsService, "
    "AppService, OpenF1Service и CacheService — бизнес-логику, модели App и "
    "PilotStanding — представление данных. Тесты расположены в src/test/java и "
    "используют H2."
)
add_par(
    "В репозиторий не попадают артефакты сборки, логи, временные файлы IDE и "
    "локальные параметры подключения. Пароли по умолчанию допустимы только для "
    "демонстрации; в production они задаются переменными окружения. Файл schema.sql "
    "является обязательной частью поставки, поскольку содержит полный DDL и "
    "начальные данные."
)

add_sub("5.2. Инструкция по запуску (README.md)")
add_par(
    "README.md содержит назначение проекта, соответствие требованиям варианта 1, "
    "архитектуру, стек, быстрый старт, описание учётных записей, REST API, примеры "
    "curl-запросов, структуру базы, алгоритм мониторинга, тестирование, структуру "
    "репозитория, настройки и troubleshooting. Инструкция рассчитана на разработчика, "
    "который впервые открывает проект."
)
add_par("Пошаговая инструкция запуска включает следующие действия:")
add_list([
    "клонировать репозиторий командой git clone https://github.com/GaBBiChip/monitoring-service.git;",
    "создать базу f1_db и применить schema.sql;",
    "при необходимости задать SPRING_DATASOURCE_URL, SPRING_DATASOURCE_USERNAME и SPRING_DATASOURCE_PASSWORD;",
    "собрать проект командой mvn clean package;",
    "запустить java -jar target/devops-f1-1.0.jar или mvn spring-boot:run;",
    "проверить actuator/health и открыть главную страницу;",
    "выполнить примеры curl для создания приложения и получения статистики.",
], numbered=True)
add_par(
    "В README приведены учётные записи по умолчанию admin/admin123 и api/api123, "
    "а также предупреждение о необходимости их замены. Для проверки API используются "
    "команды с флагом -u и заголовком Content-Type: application/json. Пример создания "
    "приложения и пример запроса статистики приведены в приложении В."
)
add_par(
    "Раздел troubleshooting описывает типичные проблемы: ошибку подключения к MySQL, "
    "занятый порт 8080, отсутствие таблиц, неверный пароль и пустую турнирную таблицу. "
    "Для каждой проблемы указаны причина и способ решения. Это снижает стоимость "
    "сопровождения и соответствует требованию о наличии README с инструкцией по "
    "запуску и SQL-скриптом."
)

# =====================================================================
# ЗАКЛЮЧЕНИЕ
# =====================================================================
add_structural("Заключение")
add_par(
    "В ходе работы разработан сервис мониторинга доступности на Java 17 и Spring Boot "
    "3.5 с хранением данных в MySQL 8.0. Цель работы достигнута: сервис автоматически "
    "опрашивает внешние приложения, сохраняет историю проверок, агрегирует периоды "
    "недоступности и предоставляет статистику через REST API. Все задачи, "
    "поставленные во введении, выполнены."
)
add_par(
    "В первой главе проанализирована предметная область, выделены роли "
    "администратора и пользователя API, сформулированы бизнес-требования и "
    "техническое задание. Во второй главе спроектированы многослойная архитектура, "
    "логическая модель базы данных, контракты REST API и система защиты. В третьей "
    "главе реализованы планировщик, HTTP-опрос, классификация ошибок, агрегация "
    "интервалов, расчёт uptime и клиентский интерфейс. В четвёртой главе проведено "
    "тестирование и развёртывание, в пятой — подготовлены репозиторий и README."
)
add_par(
    "Количественные результаты подтверждают работоспособность решения: 14 "
    "автоматических тестов проходят без ошибок; на реальной MySQL обработано 4320 "
    "проверок за три дня; для приложения OpenF1 API рассчитан uptime 99,33 % и "
    "построены три периода недоступности; проверены коды ответа 200, 201, 400, 401, "
    "403, 409 и 503. Сервис корректно различает ответ DOWN и сетевую ошибку ERROR, "
    "что было обязательным требованием варианта 1."
)
add_par(
    "Практическая значимость работы заключается в возможности повторного "
    "использования сервиса для любых HTTP-приложений: добавление новой цели "
    "выполняется через API без изменения кода. Решение имеет ограничения: Basic Auth "
    "без HTTPS подходит только для доверенной сети, а для больших объёмов истории "
    "потребуется партиционирование или archival-стратегия. Эти направления "
    "определены как дальнейшее развитие."
)
add_par(
    "В процессе выполнения практики сформированы и закреплены профессиональные "
    "компетенции ПК 11.1–ПК 11.6: сбор и анализ информации, проектирование базы "
    "данных, разработка объектов базы, реализация в конкретной СУБД, администрирование "
    "и защита информации. Кроме того, развиты общие компетенции ОК 1, ОК 2, ОК 4, "
    "ОК 5, ОК 7 и ОК 09: выбор способов решения задач, работа с информационными "
    "технологиями, взаимодействие в команде, письменная коммуникация, "
    "ресурсосбережение и работа с профессиональной документацией."
)

# =====================================================================
# ИСТОЧНИКИ
# =====================================================================
add_structural("Список использованных источников")
sources = [
    "Федеральный закон от 27.07.2006 № 149-ФЗ «Об информации, информационных технологиях и о защите информации» (с изм. и доп.).",
    "ГОСТ 7.32-2017. Система стандартов по информации, библиотечному и издательскому делу. Отчет о научно-исследовательской работе. Структура и правила оформления. – Москва : Стандартинформ, 2017. – 27 с.",
    "ГОСТ Р 7.0.5-2008. Система стандартов по информации, библиотечному и издательскому делу. Библиографическая ссылка. Общие требования и правила составления. – Москва : Стандартинформ, 2008. – 23 с.",
    "Буч Г. Язык UML. Руководство пользователя / Г. Буч, Дж. Рамбо, А. Якобсон. – 2-е изд. – Москва : ДМК Пресс, 2007. – 496 с.",
    "Гамма Э. Приемы объектно-ориентированного проектирования. Паттерны проектирования / Э. Гамма, Р. Хелм, Р. Джонсон, Дж. Влиссидес. – Санкт-Петербург : Питер, 2007. – 366 с.",
    "Крэг Л. Spring в действии / Л. Крэг. – 6-е изд. – Москва : ДМК Пресс, 2023. – 560 с.",
    "Фаулер М. Архитектура корпоративных программных приложений / М. Фаулер. – Москва : Вильямс, 2006. – 544 с.",
    "Хорстманн К. Java. Библиотека профессионала. Том 1. Основы / К. Хорстманн. – 11-е изд. – Москва : Диалектика, 2020. – 864 с.",
    "Шилдт Г. Java. Полное руководство / Г. Шилдт. – 12-е изд. – Москва : Диалектика, 2022. – 1344 с.",
    "MySQL 8.0 Reference Manual. – Oracle, 2026. – URL: https://dev.mysql.com/doc/refman/8.0/en/ (дата обращения: 10.12.2026).",
    "Spring Boot Reference Documentation. – 2026. – URL: https://docs.spring.io/spring-boot/docs/current/reference/html/ (дата обращения: 10.12.2026).",
    "Spring Security Reference. – 2026. – URL: https://docs.spring.io/spring-security/reference/ (дата обращения: 10.12.2026).",
    "Apache Maven Project Documentation. – 2026. – URL: https://maven.apache.org/guides/ (дата обращения: 10.12.2026).",
    "Docker Documentation. – 2026. – URL: https://docs.docker.com/ (дата обращения: 10.12.2026).",
    "OpenF1 API Documentation. – 2026. – URL: https://openf1.org/ (дата обращения: 10.12.2026).",
    "MDN Web Docs. Fetch API. – 2026. – URL: https://developer.mozilla.org/ru/docs/Web/API/Fetch_API (дата обращения: 10.12.2026).",
    "OWASP Top 10:2021. The Ten Most Critical Web Application Security Risks. – 2021. – URL: https://owasp.org/Top10/ (дата обращения: 10.12.2026).",
    "NIST Special Publication 800-63B. Digital Identity Guidelines. – Gaithersburg : NIST, 2017. – 78 p.",
    "Beyer B. Site Reliability Engineering: How Google Runs Production Systems / B. Beyer, C. Jones, J. Petoff, N. R. Murphy. – Sebastopol : O’Reilly Media, 2016. – 552 p.",
    "Humble J. Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation / J. Humble, D. Farley. – Boston : Addison-Wesley, 2010. – 512 p.",
    "Newman S. Building Microservices: Designing Fine-Grained Systems / S. Newman. – 2nd ed. – Sebastopol : O’Reilly Media, 2021. – 616 p.",
    "Richardson C. Microservices Patterns: With Examples in Java / C. Richardson. – Shelter Island : Manning, 2018. – 520 p.",
]
for i, src in enumerate(sources, 1):
    p = add_par(f"{i}. {src}", indent=Cm(0), size=14, space_after=0)
    p.paragraph_format.left_indent = Cm(0)
    p.paragraph_format.first_line_indent = Cm(0)

# =====================================================================
# ПРИЛОЖЕНИЯ
# =====================================================================
add_structural("Приложения")
add_par(
    "В приложении А приведены листинги ключевых модулей сервиса, в приложении Б — "
    "скриншоты работы интерфейса и примеры JSON-ответов, в приложении В — ссылка на "
    "репозиторий и фрагмент README. На все приложения есть ссылки в основной части "
    "отчёта."
)

add_structural("Приложение А")
add_par("**Листинг ключевых модулей кода и SQL-скрипта**", align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0))
add_par(
    "Ниже приведены фрагменты schema.sql, HealthCheckService, DowntimeAggregator, "
    "StatsService и SecurityConfig. Полные файлы доступны в репозитории.",
    indent=Cm(1.25), size=12,
)
for title, path, start, end in [
    ("А.1. Фрагмент schema.sql", r"C:\pon\schema.sql", 1, 90),
    ("А.2. HealthCheckService", r"C:\pon\src\main\java\com\gabbichip\f1\service\HealthCheckService.java", 1, 181),
    ("А.3. DowntimeAggregator", r"C:\pon\src\main\java\com\gabbichip\f1\service\DowntimeAggregator.java", 1, 84),
    ("А.4. StatsService", r"C:\pon\src\main\java\com\gabbichip\f1\service\StatsService.java", 1, 161),
    ("А.5. SecurityConfig", r"C:\pon\src\main\java\com\gabbichip\f1\config\SecurityConfig.java", 1, 43),
]:
    p = add_par(title, indent=Cm(0), size=12, space_before=12, space_after=6, keep_with_next=True)
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    add_code_block("\n".join(lines[start - 1:end]), size=8)

add_structural("Приложение Б")
add_par("**Скриншоты работы интерфейса и примеры JSON-ответов**", align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0))
add_par(
    "На рисунке Б.1 показана главная страница с турнирной таблицей, на рисунке Б.2 — "
    "таблица положения в чемпионате, на рисунке Б.3 — результаты последней гонки. "
    "Рисунки Б.4–Б.6 демонстрируют ответы REST API и разграничение доступа.",
    indent=Cm(1.25), size=12,
)
add_figure("ui_top.png", "Рисунок Б.1 – Главная страница сервиса", 15.8)
add_figure("ui_standings.png", "Рисунок Б.2 – Турнирная таблица", 15.8)
add_figure("ui_lastrace.png", "Рисунок Б.3 – Результаты последней гонки", 15.8)
add_figure("api_stats.png", "Рисунок Б.4 – Ответы API uptime и downtimes", 16.2)
add_figure("api_security.png", "Рисунок Б.5 – Создание приложения и отказ без авторизации", 16.2)
add_par(
    "Пример ответа POST /api/admin/apps (HTTP 201): "
    "{\"status\":\"success\",\"app\":{\"id\":9,\"name\":\"Demo Service\","
    "\"url\":\"https://example.com/actuator/health\",\"checkIntervalSec\":120,"
    "\"active\":true}}.",
    indent=Cm(0), size=12,
)
add_par(
    "Пример ответа GET /api/stats/downtimes: "
    "[{\"start_time\":\"2026-12-10T18:00\",\"end_time\":\"2026-12-10T18:15\","
    "\"reason\":\"DOWN: status=DOWN\",\"duration_sec\":900,\"app_name\":\"OpenF1 API\","
    "\"ongoing\":false}].",
    indent=Cm(0), size=12,
)

add_structural("Приложение В")
add_par("**Ссылка на репозиторий и фрагмент README.md**", align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0))
add_par(
    "Репозиторий проекта: https://github.com/GaBBiChip/monitoring-service. "
    "Репозиторий содержит исходный код, schema.sql, README.md, Dockerfile, "
    "docker-compose.yml и тесты. Перед сдачей необходимо убедиться, что проект "
    "загружен в ветку main и доступен по ссылке.",
    indent=Cm(1.25), size=12,
)
add_par("Фрагмент README.md с инструкцией запуска:", indent=Cm(0), size=12, space_before=12)
add_code_block(
    "# F1 Monitoring Service\n"
    "\n"
    "## Быстрый старт\n"
    "1. Создайте базу данных:\n"
    "   CREATE DATABASE f1_db CHARACTER SET utf8mb4;\n"
    "2. Примените схему:\n"
    "   mysql -uroot -p f1_db < schema.sql\n"
    "3. Задайте параметры подключения (или отредактируйте application.properties):\n"
    "   SPRING_DATASOURCE_URL=jdbc:mysql://localhost:3306/f1_db\n"
    "   SPRING_DATASOURCE_USERNAME=root\n"
    "   SPRING_DATASOURCE_PASSWORD=root\n"
    "4. Соберите и запустите:\n"
    "   mvn clean package\n"
    "   java -jar target/devops-f1-1.0.jar\n"
    "5. Проверьте:\n"
    "   curl http://localhost:8080/actuator/health\n"
    "\n"
    "## Учётные записи по умолчанию\n"
    "admin / admin123 — роль ADMIN\n"
    "api / api123 — роль API\n"
    "\n"
    "## Пример запроса статистики\n"
    "curl -u api:api123 \"http://localhost:8080/api/stats/uptime?from=2026-12-08T00:00:00&to=2026-12-11T00:00:00&appId=1\"\n",
    size=9,
)

doc.save(str(OUT))
print("saved", OUT)
