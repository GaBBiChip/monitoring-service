# F1 Monitoring Service

Сервис мониторинга доступности внешних API с REST-интерфейсом, хранением метрик в PostgreSQL, автоматическим опросом по расписанию и статистикой uptime/downtime.

Проект выполнен в рамках **производственной практики ПМ.11 «Разработка, администрирование и защита баз данных»** (вариант 1 — сервис мониторинга на Java + Spring Boot). Учебный прототип на MySQL перенесён на PostgreSQL 16; схема управляется миграциями Flyway, доступ разграничен ролями СУБД, настроены резервное копирование и проверка восстановления.

> **Ссылка на репозиторий:** <https://github.com/GaBBiChip/monitoring-service>

---

## Содержание

- [Что делает проект](#что-делает-проект)
- [Стек технологий](#стек-технологий)
- [Архитектура](#архитектура)
- [Быстрый старт](#быстрый-старт)
- [Миграции базы данных](#миграции-базы-данных)
- [Роли и права доступа](#роли-и-права-доступа)
- [Резервное копирование и восстановление](#резервное-копирование-и-восстановление)
- [Подключение MS Access через ODBC](#подключение-ms-access-через-odbc)
- [Информационная безопасность](#информационная-безопасность)
- [Учётные записи приложения](#учётные-записи-приложения)
- [REST API](#rest-api)
- [Структура базы данных](#структура-базы-данных)
- [Алгоритм мониторинга](#алгоритм-мониторинга)
- [Тестирование](#тестирование)
- [Структура репозитория](#структура-репозитория)
- [Настройки](#настройки)
- [Troubleshooting](#troubleshooting)

---

## Что делает проект

- Опрашивает наблюдаемые приложения по HTTP с индивидуальным интервалом (`apps.check_interval_sec`).
- Сохраняет каждую проверку в `health_checks`: статус, время ответа, текст ошибки, источник.
- Различает три состояния:
  - **UP** — сервис ответил успешно;
  - **DOWN** — сервис ответил ошибкой `429`/`5xx` или вернул `{"status":"DOWN"}`;
  - **ERROR** — сервис не ответил (таймаут, отказ соединения) или вернул другую ошибку.
- Склеивает подряд идущие неудачные проверки в интервалы `downtime_periods`; незакрытый интервал хранится с `end_time = NULL`.
- Считает uptime по формуле `(T_общ - T_недоступности) / T_общ * 100`.
- Отдаёт статистику через REST API в JSON.
- Позволяет добавлять, отключать и удалять наблюдаемые приложения через API.
- Обновляет турнирную таблицу OpenF1 каждые 5 минут и показывает веб-интерфейс со standings, калькулятором шансов и результатами последней гонки.
- Защищён Basic Auth; пароли хранятся в PostgreSQL в виде BCrypt-хэшей, роли — `ADMIN` и `API`.

---

## Стек технологий

| Технология | Версия | Назначение |
|---|---|---|
| Java | 17 (Eclipse Temurin) | Язык разработки |
| Spring Boot | 3.5.16 | REST API, DI, планировщик |
| Spring Security | 6.x | Basic Auth, BCrypt, роли |
| Spring Boot Actuator | 3.5.16 | Health/Info/Metrics |
| Spring JDBC | 6.x | Работа с PostgreSQL через `JdbcTemplate` |
| PostgreSQL | 16.4 | Хранение конфигурации и метрик |
| Flyway | 11.x | Версионирование схемы базы данных |
| pgJDBC | 42.x | Драйвер JDBC для PostgreSQL |
| H2 | 2.x (test scope) | Интеграционные тесты в режиме PostgreSQL |
| Maven | 3.10+ | Сборка |
| psqlODBC | 18.00 | Доступ к представлениям из MS Access |
| MS Access | 2016+ | Просмотр статистики и отчётов |
| Gson | 2.11.0 | Разбор JSON OpenF1 |
| OpenF1 API | v1 | Внешний источник данных F1 |

---

## Архитектура

Схема компонентов: [`f1_architecture.drawio`](f1_architecture.drawio) (открывается в [draw.io](https://app.diagrams.net/) или VS Code с расширением Draw.io Integration).

```text
┌─────────────────────┐      HTTP GET       ┌──────────────────────┐
│  HealthCheckService │ ──────────────────> │  Наблюдаемые API     │
│  @Scheduled 60 сек  │ <────────────────── │  (OpenF1 и др.)      │
└──────────┬──────────┘   200 / 429 / 5xx   └──────────────────────┘
           │
           │ INSERT health_checks
           ▼
┌─────────────────────┐      пересчёт       ┌──────────────────────┐
│     PostgreSQL      │ <────────────────── │ DowntimeAggregator   │
│ apps, health_checks │                     │ DOWN/ERROR → периоды │
│ downtime_periods    │                     └──────────────────────┘
│ users, standings    │
│ audit_log, backup_log
└──────────┬──────────┘
           │ SELECT / представления
           ▼
┌─────────────────────┐      JSON           ┌──────────────────────┐
│    StatsService     │ ──────────────────> │  REST API / frontend │
│  uptime, downtimes  │                     │  Basic Auth          │
└─────────────────────┘                     └──────────────────────┘
```

**Поток данных:**

1. Планировщик просыпается каждую минуту и выбирает приложения, у которых истёк `check_interval_sec`.
2. `HealthCheckService` выполняет GET-запрос с таймаутом и повторами для `429`/`5xx`.
3. Результат сохраняется в `health_checks`.
4. `DowntimeAggregator` пересчитывает периоды недоступности по истории проверок.
5. `StatsService` агрегирует данные за запрошенный интервал и отдаёт JSON.
6. `OpenF1Service` отдельным расписанием обновляет турнирную таблицу `standings` и кэширует ответы.

---

## Быстрый старт

### 1. PostgreSQL

Требуется PostgreSQL 16.x (в учебном стенде используется портативная сборка в `C:\pg\pgsql`, данные — `C:\pg\data`). Сервер должен принимать SSL-подключения: в `postgresql.conf` задано `ssl = on`, в `pg_hba.conf` для TCP разрешены только `hostssl`-записи.

```powershell
C:\pg\pgsql\bin\pg_ctl.exe -D C:\pg\data start
```

### 2. Роли и база данных

Скрипты выполняются от суперпользователя `postgres`:

```powershell
$env:PGPASSWORD = "postgres"
C:\pg\pgsql\bin\psql.exe -h localhost -p 5432 -U postgres -f db/security/01_create_roles.sql
C:\pg\pgsql\bin\psql.exe -h localhost -p 5432 -U postgres -f db/security/02_create_database.sql
```

`01_create_roles.sql` создаёт роли `f1_owner`, `f1_app`, `f1_analyst`, `f1_auditor`, `f1_backup`; `02_create_database.sql` создаёт базу `f1_db` и передаёт её в собственность `f1_owner`.

### 3. Миграции Flyway

```powershell
mvn flyway:migrate
```

Параметры подключения заданы в `pom.xml` (`flyway.url`, `flyway.user = f1_owner`, `flyway.password`). Миграции `V1`–`V4` создают схему, журналы, представления, функцию `calc_uptime`, процедуру `sp_log_backup` и триггеры. Повторный запуск идемпотентен: Flyway применяет только новые версии.

### 4. Права доступа

После миграций выдаются права прикладным ролям:

```powershell
C:\pg\pgsql\bin\psql.exe -h localhost -p 5432 -U postgres -d f1_db -f db/security/03_grants.sql
```

Проверка матрицы прав:

```powershell
python db/security/check_privileges.py
```

Ожидаемый результат — 29 проверок PASS.

### 5. Запуск приложения

```powershell
mvn spring-boot:run
```

Приложение подключается к `jdbc:postgresql://localhost:5432/f1_db?sslmode=require` под ролью `f1_app`. При первом запуске `DataInitializer` создаёт пользователей `admin` и `api`, записывая в БД только BCrypt-хэши паролей.

После запуска:

- приложение — <http://localhost:8080>
- health — <http://localhost:8080/actuator/health>

---

## Миграции базы данных

| Версия | Файл | Содержание |
|---|---|---|
| V1 | `V1__baseline_schema.sql` | Базовая схема: `users`, `roles`, `apps`, `health_checks`, `downtime_periods`, `standings`, индексы и ограничения |
| V2 | `V2__alter_tables_audit_backup.sql` | `ALTER TABLE` для `users.role`, новые таблицы `audit_log` и `backup_log`, внешние ключи и индексы |
| V3 | `V3__functions_and_views.sql` | Функция `calc_uptime`, процедура `sp_log_backup`, представления для аналитика и аудитора |
| V4 | `V4__triggers.sql` | Триггеры аудита, обновления `updated_at`, проверки периода недоступности и журналирования изменений |

История применённых миграций хранится в таблице `flyway_schema_history`. Откат в учебном стенде не используется: изменения оформляются новой миграцией, а восстановление выполняется из резервной копии.

---

## Роли и права доступа

| Роль | Назначение | Основные права |
|---|---|---|
| `f1_owner` | Владелец схемы, миграции Flyway | Все объекты схемы `public`, создание и изменение таблиц |
| `f1_app` | Приложение Spring Boot | `SELECT/INSERT/UPDATE/DELETE` по прикладным таблицам, `EXECUTE calc_uptime`, без прямого доступа к журналам |
| `f1_analyst` | Аналитик и MS Access | Только `SELECT` по представлениям `v_app_availability`, `v_open_downtimes`, `v_recent_checks`, `v_failed_checks`, `v_daily_uptime_7d` |
| `f1_auditor` | Аудитор | Только `SELECT` по `v_audit_recent` и `v_backup_summary` |
| `f1_backup` | Резервное копирование | `SELECT` по всем таблицам, `USAGE/SELECT` по последовательностям, `CALL sp_log_backup` |

Принципы разграничения:

- `PUBLIC` лишён прав на схему `public` и все таблицы/последовательности;
- приложение не читает `audit_log` и `backup_log` напрямую — записи выполняют `SECURITY DEFINER`-функции и триггеры;
- аналитик и аудитор работают только через представления, созданные с правами владельца;
- `REVOKE` и `GRANT` оформлены отдельным скриптом `db/security/03_grants.sql`, а проверяются скриптом `check_privileges.py`.

---

## Резервное копирование и восстановление

### Ежедневный бэкап

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup/backup_f1.ps1
```

Скрипт:

1. запускает `pg_dump --format=custom --compress=6` от роли `f1_backup`;
2. сохраняет дамп в `backups/f1_db_YYYYMMDD_HHMMSS.dump`;
3. проверяет код возврата и размер файла;
4. вызывает `sp_log_backup`, которая пишет строку `SUCCESS` или `FAILED` в `backup_log`;
5. дублирует результат в `docs/logs/backup_runs.log`.

### Расписание

Задача планировщика Windows `F1_DB_Backup` запускается ежедневно в 02:00:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup/register_task.ps1
schtasks /Query /TN F1_DB_Backup /V /FO LIST
```

Для Linux/WSL подготовлен cron-файл `scripts/backup/cron_f1_backup` (запуск в 02:00).

### Проверка восстановления

```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup/restore_test.ps1
```

Скрипт пересоздаёт базу `f1_db_restore`, разворачивает последний дамп командой

```text
pg_restore --no-owner --no-privileges --exit-on-error
```

сравнивает количество строк в семи таблицах и проверяет наличие представлений, триггеров и функции `calc_uptime`. Для `backup_log` допускается разница в одну строку: запись о текущем бэкапе добавляется в основную базу уже после снятия дампа. Результат фиксируется в `backup_log` типом `RESTORE_TEST` и в `docs/logs/restore_test.log`.

---

## Подключение MS Access через ODBC

1. Зарегистрировать драйвер psqlODBC и создать пользовательский DSN:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/access/setup_odbc_dsn.ps1
```

2. Собрать файл `docs/access/F1_Monitoring.accdb` со связанными представлениями и сохранёнными запросами:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/access/build_access_db.ps1
```

DSN `f1_analyst_dsn` использует роль `f1_analyst` и SSL-режим `require`. В Access доступны пять связанных представлений, запросы «Суточный отчёт», «Открытые простои», «Ошибки проверок» и локальная таблица `access_settings`. Прямой доступ к таблицам `apps`, `health_checks` и `downtime_periods` у аналитика отсутствует.

> В учебной среде MS Access может быть не установлен. В этом случае файл `.accdb` собирается программно, а чтение через DAO/ODBC проверяется скриптом; макет формы в отчёте помечен как проектная компоновка.

---

## Информационная безопасность

- Пароли приложения хранятся только в виде BCrypt-хэшей (стоимость 10); CHECK-ограничение требует префикс `$2` и длину не менее 50 символов.
- Пароли ролей СУБД хранятся в виде SCRAM-SHA-256.
- TCP-подключения разрешены только по SSL/TLS (`hostssl` в `pg_hba.conf`, `sslmode=require` в JDBC URL).
- SQL-запросы приложения параметризованы (`PreparedStatement`); конкатенация пользовательского ввода не используется.
- DDL-операции журналируются (`log_statement = 'ddl'`), изменения прикладных таблиц фиксируются триггерами в `audit_log`.
- Роли СУБД разделены по назначению; приложение работает с минимальными правами.
- Резервные копии создаются отдельной ролью `f1_backup`, доступ к журналам бэкапа — только у аудитора.

---

## Учётные записи приложения

| Пользователь | Пароль по умолчанию | Роль | Права |
|---|---|---|---|
| `admin` | `admin123` | `ADMIN` | Управление приложениями, статистика, metrics, ручное обновление |
| `api` | `api123` | `API` | Только статистика `/api/stats/**` |

Пароли по умолчанию задаются переменными окружения и используются **только при первом создании пользователя**:

```bash
ADMIN_PASSWORD=change-me
API_PASSWORD=change-me-too
```

После первого запуска пароль в БД не перезаписывается. Чтобы сменить пароль, обновите `password_hash` (BCrypt) или удалите пользователя и перезапустите приложение.

Правила доступа:

- `/`, `/api/standings`, `/api/probability`, `/api/last-race`, `/actuator/health`, `/actuator/info` — без авторизации;
- `/api/stats/**` — `ADMIN` или `API`;
- `/api/admin/**`, `/api/update`, `/actuator/metrics` — только `ADMIN`;
- CSRF отключён (stateless REST API), сессии не создаются.

---

## REST API

| Метод | Путь | Авторизация | Назначение |
|---|---|---|---|
| GET | `/api/standings` | — | Турнирная таблица |
| GET | `/api/probability?driver=...` | — | Вероятность чемпионства |
| GET | `/api/last-race` | — | Результаты последней гонки |
| POST | `/api/update` | ADMIN | Ручное обновление standings |
| GET | `/api/admin/apps` | ADMIN | Список наблюдаемых приложений |
| POST | `/api/admin/apps` | ADMIN | Добавить приложение |
| DELETE | `/api/admin/apps/{id}` | ADMIN | Удалить приложение |
| POST | `/api/admin/apps/{id}/toggle` | ADMIN | Включить/выключить приложение |
| GET | `/api/stats/uptime?from=...&to=...&appId=...` | ADMIN/API | Процент доступности |
| GET | `/api/stats/downtimes?from=...&to=...&appId=...` | ADMIN/API | Периоды недоступности |
| GET | `/actuator/health` | — | Health приложения |
| GET | `/actuator/metrics` | ADMIN | Метрики |

Параметры `from` и `to` — ISO-8601 без часового пояса, например `2026-12-15T00:00:00`. `appId` необязателен: без него статистика считается по всем приложениям.

### Примеры

```bash
curl http://localhost:8080/api/standings
curl -u api:api123 \
  "http://localhost:8080/api/stats/uptime?from=2026-12-15T00:00:00&to=2026-12-19T00:00:00"
curl -u admin:admin123 -X POST http://localhost:8080/api/admin/apps \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Example API\",\"url\":\"https://example.com/actuator/health\",\"checkIntervalSec\":60}"
```

Дымовой тест API:

```powershell
python scripts/api_smoke_test.py
```

Скрипт проверяет 14 сценариев: health, SSL-подключение к PostgreSQL, публичные методы, Basic Auth, статистику uptime и периоды недоступности.

---

## Структура базы данных

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `roles` | Справочник ролей | `code` (PK), `description` |
| `users` | Пользователи и роли | `username` (UNIQUE), `password_hash` (BCrypt), `role` (FK), `enabled` |
| `apps` | Наблюдаемые приложения | `name` (UNIQUE), `url`, `check_interval_sec`, `is_active`, `last_status`, `last_checked_at` |
| `health_checks` | История проверок | `app_id` (FK), `check_time`, `status`, `response_time_ms`, `error_message`, `source` |
| `downtime_periods` | Агрегированные периоды недоступности | `app_id` (FK), `start_time`, `end_time` (NULL — идёт), `reason`, `duration_sec` |
| `standings` | Турнирная таблица | `name`, `points`, `number`, `team` |
| `audit_log` | Журнал изменений | `table_name`, `operation`, `row_id`, `old_data`, `new_data`, `changed_by`, `changed_at` |
| `backup_log` | Журнал резервного копирования | `backup_type`, `file_name`, `size_bytes`, `duration_ms`, `status`, `performed_by`, `created_at` |

Представления:

- `v_app_availability` — сводка доступности по приложениям;
- `v_open_downtimes` — незакрытые периоды недоступности;
- `v_recent_checks` — последние проверки;
- `v_failed_checks` — неуспешные проверки с причиной;
- `v_daily_uptime_7d` — суточный uptime за семь дней;
- `v_audit_recent` — последние записи аудита;
- `v_backup_summary` — сводка по резервным копиям.

Связи: `health_checks.app_id → apps.id` и `downtime_periods.app_id → apps.id` с `ON DELETE CASCADE`; `users.role → roles.code` с `ON UPDATE CASCADE` и `ON DELETE RESTRICT`.

---

## Алгоритм мониторинга

### Расписание

- `HealthCheckService` — `@Scheduled(fixedDelay = 60 сек)`. На каждом тике проверяются только приложения, у которых с последней проверки прошло не меньше `check_interval_sec`.
- `OpenF1Service` — обновление `standings` раз в 5 минут (`app.openf1.refresh-interval-ms`), первый запуск через 60 секунд.
- Планировщик можно выключить свойством `app.scheduling.enabled=false` (используется в тестах).

### Классификация результата

| Ситуация | Статус | Пояснение |
|---|---|---|
| HTTP 2xx, тело `{"status":"UP"}` или JSON без поля `status` | `UP` | Сервис доступен |
| HTTP 429/5xx | `DOWN` | Сервис ответил ошибкой |
| HTTP 2xx, тело `{"status":"DOWN"}` или `OUT_OF_SERVICE` | `DOWN` | Сервис сам сообщил о недоступности |
| Таймаут, `ConnectException`, прочие сетевые ошибки | `ERROR` | Сервис не ответил |
| Прочие HTTP 4xx | `ERROR` | Ошибка запроса/конфигурации |

Для `429` и `5xx` выполняются до двух повторов с задержкой 3 секунды.

### Агрегация недоступности

`DowntimeAggregator` пересобирает периоды для приложения после каждой проверки:

- подряд идущие `DOWN`/`ERROR` объединяются в один интервал;
- интервал закрывается временем первой успешной проверки `UP`;
- если успешной проверки ещё не было, `end_time = NULL`;
- операция идемпотентна: старые периоды удаляются и создаются заново в одной транзакции.

### Расчёт uptime

```text
uptime = (T_общ - T_недоступности) / T_общ * 100
```

- `T_общ` — длительность запрошенного интервала `[from, to]`;
- `T_недоступности` — сумма пересечений периодов `downtime_periods` с `[from, to]`;
- незакрытые периоды учитываются до текущего момента;
- дополнительно возвращается `checks_uptime_percent` — доля проверок `UP`.

Серверная функция `calc_uptime(app_id, from, to)` инкапсулирует этот расчёт и доступна роли `f1_app`.

---

## Тестирование

```bash
mvn test
```

Тесты используют встроенную H2 в режиме PostgreSQL (`src/test/resources/schema.sql`, `data.sql`), поэтому внешняя БД и Docker не нужны. Планировщик в тестах отключён (`app.scheduling.enabled=false`), обращения к OpenF1 API не выполняются.

Покрытые сценарии:

- `ApiSecurityTest` — публичные эндпоинты, `401` без авторизации, `403` для роли `API` на управление приложениями, создание/удаление приложения администратором, валидация URL;
- `AppServiceTest` — чтение и добавление приложения;
- `StandingsServiceTest` — standings и расчёт вероятности;
- `StatsServiceTest` — формула uptime, счётчики статусов, пересечение периодов, валидация интервала;
- `DowntimeAggregatorTest` — склейка подряд идущих ошибок, закрытие периода по `UP`, идемпотентность.

Всего 14 тестов; `mvn test` завершается без внешней БД и без обращений к OpenF1.

Дополнительные проверки на реальной PostgreSQL:

```powershell
python db/scripts/run_db_checks.py
python db/security/check_privileges.py
python scripts/api_smoke_test.py
```

---

## Структура репозитория

```text
.
├── src/main/java/com/gabbichip/f1
│   ├── config          # SecurityConfig, SchedulingConfig, DataInitializer, UserDetailsService
│   ├── controller      # F1Controller, AdminController, ApiExceptionHandler
│   ├── model           # App, PilotStanding
│   └── service         # HealthCheckService, DowntimeAggregator, StatsService, OpenF1Service, CacheService
├── src/main/resources
│   ├── application.properties
│   ├── db/migration    # V1–V4 Flyway
│   └── static          # index.html, css, js
├── src/test            # JUnit 5 + H2 (PostgreSQL mode)
├── db
│   ├── security        # роли, база, GRANT/REVOKE, check_privileges.py
│   └── scripts         # DML, транзакции, целостность, EXPLAIN, проверки
├── scripts
│   ├── access          # ODBC DSN и сборка MS Access
│   ├── backup          # pg_dump, restore_test, планировщик, cron
│   └── api_smoke_test.py
├── docs
│   ├── access          # F1_Monitoring.accdb
│   ├── diagrams        # логическая и физическая ER-модели
│   ├── logs            # журналы проверок и бэкапов
│   └── screenshots     # иллюстрации для отчёта
├── backups             # дампы f1_db_*.dump
├── pom.xml
└── README.md
```

---

## Настройки

| Переменная / свойство | По умолчанию | Назначение |
|---|---|---|
| `SPRING_DATASOURCE_URL` | `jdbc:postgresql://localhost:5432/f1_db?sslmode=require` | URL PostgreSQL |
| `SPRING_DATASOURCE_USERNAME` | `f1_app` | Роль приложения |
| `SPRING_DATASOURCE_PASSWORD` | `F1_app_2026!` | Пароль роли приложения |
| `SPRING_FLYWAY_USER` | `f1_owner` | Роль-владелец миграций |
| `SPRING_FLYWAY_PASSWORD` | `F1_owner_2026!` | Пароль владельца миграций |
| `SERVER_PORT` | `8080` | Порт приложения |
| `ADMIN_PASSWORD` | `admin123` | Пароль администратора при первом запуске |
| `API_PASSWORD` | `api123` | Пароль API-пользователя при первом запуске |
| `app.monitoring.poll-interval-ms` | `60000` | Период пробуждения планировщика |
| `app.monitoring.request-timeout-sec` | `15` | Таймаут HTTP-запроса |
| `app.openf1.refresh-interval-ms` | `300000` | Период обновления standings |
| `app.scheduling.enabled` | `true` | Включение `@Scheduled` |

---

## Troubleshooting

**Приложение не подключается к PostgreSQL.**  
Проверьте, что сервер запущен (`pg_ctl status`), база `f1_db` создана, роли `f1_owner` и `f1_app` существуют, а `pg_hba.conf` разрешает `hostssl` для `localhost`. JDBC URL должен содержать `sslmode=require`.

**`FATAL: no pg_hba.conf entry for host ...`**  
Добавьте строку `hostssl f1_db f1_app 127.0.0.1/32 scram-sha-256` и перезагрузите конфигурацию: `SELECT pg_reload_conf();`.

**Flyway не применяет миграции.**  
Проверьте права `f1_owner` на схему `public` и таблицу `flyway_schema_history`. Не изменяйте уже применённые файлы `V1`–`V4`: для изменений создавайте новую миграцию.

**`401 Unauthorized` на `/api/stats/**`.**  
Передайте Basic Auth: `curl -u admin:admin123 ...` или `-u api:api123 ...`.

**`403 Forbidden` на `/api/admin/**`.**  
Пользователь `api` не имеет роли `ADMIN`; используйте `admin`.

**Нет данных в статистике.**  
Проверьте, что приложения активны (`is_active = true`), а планировщик включён. Первый опрос выполняется сразу после старта; при `check_interval_sec = 300` следующие — через 5 минут.

**`pg_dump: error: query failed: ERROR: permission denied for table ...`**  
Убедитесь, что бэкап выполняется от роли `f1_backup` и что после создания новых таблиц повторно применены `ALTER DEFAULT PRIVILEGES` из `03_grants.sql`.

**Ошибка `Communications link failure` в тестах.**  
Тесты должны использовать H2 из `src/test/resources/application.properties`; убедитесь, что файл не переопределён.

---

## Автор

Файзулов Руслан Ринатович  
Производственная практика ПМ.11, группа 9-ПРГ401, 2026 г.  
<https://github.com/GaBBiChip/monitoring-service>
