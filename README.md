# F1 Monitoring Service

Сервис мониторинга доступности внешних API с REST-интерфейсом, хранением метрик в MySQL, автоматическим опросом по расписанию и статистикой uptime/downtime.

Проект выполнен в рамках учебной практики **ПМ.11 «Разработка, администрирование и защита баз данных»** (вариант 1 — сервис мониторинга на Java + Spring Boot + MySQL).

> **Ссылка на репозиторий:** `https://github.com/GaBBiChip/monitoring-service`

---

## Содержание

- [Что делает проект](#что-делает-проект)
- [Соответствие требованиям ПМ.11](#соответствие-требованиям-пм11)
- [Архитектура](#архитектура)
- [Стек технологий](#стек-технологий)
- [Быстрый старт](#быстрый-старт)
- [Учётные записи и безопасность](#учётные-записи-и-безопасность)
- [REST API](#rest-api)
- [Примеры запросов](#примеры-запросов)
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
- Защищён Basic Auth; пароли хранятся в MySQL в виде BCrypt-хэшей, роли — `ADMIN` и `API`.

---

## Соответствие требованиям ПМ.11

| Java 17+ | Java 17, `pom.xml` → `java.version=17` |
| Spring Boot | Spring Boot 3.5.16 |
| MySQL | MySQL 8.4, схема `schema.sql` |
| Сборка Maven | `pom.xml`, `mvn clean package` |
| Cron-опрос метрик | `HealthCheckService` → `@Scheduled`, опрос по `check_interval_sec` |
| Добавление приложений через API | `POST /api/admin/apps` |
| Статистика uptime | `GET /api/stats/uptime?from=...&to=...` |
| Периоды недоступности | `GET /api/stats/downtimes?from=...&to=...` |
| Формат Actuator `{"status":"UP|DOWN"}` | Разбор поля `status` в ответе; собственный `/actuator/health` |
| Различие «ответил DOWN» и «не ответил» | `DOWN` для 429/5xx и `status=DOWN`, `ERROR` для таймаута/сети |
| Авторизация в БД, хэширование паролей, роли | Таблица `users`, BCrypt, роли `ADMIN`/`API` |
| Защита API | Basic Auth, ограничение `/api/admin/**` и `/api/stats/**` по ролям |
| README с инструкцией и SQL-скриптом | Этот файл + `schema.sql` |
| Ссылка на репозиторий | Указана в начале README (замените на фактическую) |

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
│       MySQL         │ <────────────────── │ DowntimeAggregator   │
│ apps, health_checks │                     │ DOWN/ERROR → периоды │
│ downtime_periods    │                     └──────────────────────┘
│ users, standings    │
└──────────┬──────────┘
           │ SELECT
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

## Стек технологий

| Технология | Версия | Назначение |
|---|---|---|
| Java | 17 (Eclipse Temurin) | Язык разработки |
| Spring Boot | 3.5.16 | REST API, DI, планировщик |
| Spring Security | 6.x | Basic Auth, BCrypt, роли |
| Spring Boot Actuator | 3.5.16 | Health/Info/Metrics |
| Spring JDBC | 6.x | Работа с MySQL через `JdbcTemplate` |
| MySQL | 8.4 | Хранение конфигурации и метрик |
| H2 | 2.x (test scope) | Интеграционные тесты без внешней БД |
| Maven | 3.10+ | Сборка |
| Docker / Docker Compose | 24+ / v2 | Запуск приложения и БД |
| Gson | 2.11.0 | Разбор JSON OpenF1 |
| OpenF1 API | v1 | Внешний источник данных F1 |

---

## Быстрый старт

### Вариант 1. Docker Compose (рекомендуется)

Требуется установленный Docker Desktop.

```bash
docker compose up --build -d
```

После запуска:

- приложение — http://localhost:8080
- health — http://localhost:8080/actuator/health
- MySQL — `localhost:3307` (проброс порта, пользователь `root`, пароль `root`)

Остановка:

```bash
docker compose down
```

Полная очистка данных (нужна при изменении `schema.sql`, так как init-скрипт выполняется только для пустого volume):

```bash
docker compose down -v
```

### Вариант 2. Локальный запуск

1. Установите JDK 17+, Maven 3.10+ и MySQL 8.x.
2. Создайте базу и примените схему:

```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS f1_db CHARACTER SET utf8mb4;"
mysql -u root -p f1_db < schema.sql
```

3. При необходимости задайте параметры подключения (по умолчанию — `localhost:3306`, `root/root`):

```bash
# Windows PowerShell
$env:SPRING_DATASOURCE_URL="jdbc:mysql://localhost:3306/f1_db?useSSL=false&serverTimezone=UTC&allowPublicKeyRetrieval=true"
$env:SPRING_DATASOURCE_USERNAME="root"
$env:SPRING_DATASOURCE_PASSWORD="root"
```

4. Запустите приложение:

```bash
mvn spring-boot:run
```

5. Откройте http://localhost:8080.

> При первом запуске `DataInitializer` создаёт пользователей `admin` и `api`, записывая в БД только BCrypt-хэши паролей.

---

## Учётные записи и безопасность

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

Параметры `from` и `to` — ISO-8601 без часового пояса, например `2026-12-08T00:00:00`. `appId` необязателен: без него статистика считается по всем приложениям.

---

## Примеры запросов

### Публичные данные

```bash
curl http://localhost:8080/api/standings
curl "http://localhost:8080/api/probability?driver=Max%20Verstappen"
curl http://localhost:8080/api/last-race
curl http://localhost:8080/actuator/health
```

### Статистика (пользователь `api`)

```bash
curl -u api:api123 \
  "http://localhost:8080/api/stats/uptime?from=2026-12-08T00:00:00&to=2026-12-09T00:00:00"

curl -u api:api123 \
  "http://localhost:8080/api/stats/downtimes?from=2026-12-08T00:00:00&to=2026-12-09T00:00:00&appId=1"
```

Пример ответа `uptime`:

```json
{
  "from": "2026-12-08T00:00",
  "to": "2026-12-09T00:00",
  "window_seconds": 86400,
  "downtime_seconds": 600,
  "uptime_percent": 99.31,
  "checks_uptime_percent": 96.0,
  "total_checks": 25,
  "up_count": 24,
  "down_count": 1,
  "error_count": 0
}
```

### Добавление приложения (администратор)

```bash
curl -u admin:admin123 -X POST http://localhost:8080/api/admin/apps \
  -H "Content-Type: application/json" \
  -d "{\"name\":\"Example API\",\"url\":\"https://example.com/actuator/health\",\"checkIntervalSec\":60}"
```

Ответ `201 Created`:

```json
{
  "status": "success",
  "app": {
    "id": 3,
    "name": "Example API",
    "url": "https://example.com/actuator/health",
    "checkIntervalSec": 60,
    "active": true
  }
}
```

Ошибки валидации: `400` — нет `name`/`url`, неверный URL, интервал меньше 30 секунд; `409` — приложение с таким именем уже существует.

### Удаление и переключение

```bash
curl -u admin:admin123 -X POST http://localhost:8080/api/admin/apps/3/toggle
curl -u admin:admin123 -X DELETE http://localhost:8080/api/admin/apps/3
```

---

## Структура базы данных

Скрипт создания: [`schema.sql`](schema.sql).

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `users` | Пользователи и роли | `username` (UNIQUE), `password_hash` (BCrypt), `role`, `enabled` |
| `apps` | Наблюдаемые приложения | `name` (UNIQUE), `url`, `check_interval_sec`, `is_active` |
| `health_checks` | История проверок | `app_id` (FK), `check_time`, `status`, `response_time_ms`, `error_message`, `source` |
| `downtime_periods` | Агрегированные периоды недоступности | `app_id` (FK), `start_time`, `end_time` (NULL — идёт), `reason`, `duration_sec` |
| `standings` | Турнирная таблица | `name`, `points`, `number`, `team` |

Индексы:

- `idx_health_app_time (app_id, check_time)` — ускоряет выборку истории по приложению и периоду;
- `idx_health_status (status)` — фильтрация по статусу;
- `idx_downtime_app (app_id)` — выборка периодов приложения;
- `idx_downtime_time (start_time, end_time)` — поиск пересекающихся интервалов.

Связи: `health_checks.app_id → apps.id` и `downtime_periods.app_id → apps.id`, `ON DELETE CASCADE`.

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

---

## Тестирование

```bash
mvn test
```

Тесты используют встроенную H2 в режиме MySQL (`src/test/resources/schema.sql`, `data.sql`), поэтому внешняя БД и Docker не нужны. Планировщик в тестах отключён (`app.scheduling.enabled=false`), обращения к OpenF1 API не выполняются.

Покрытые сценарии:

- `ApiSecurityTest` — публичные эндпоинты, `401` без авторизации, `403` для роли `API` на управление приложениями, создание/удаление приложения администратором, валидация URL;
- `AppServiceTest` — чтение и добавление приложения;
- `StandingsServiceTest` — standings и расчёт вероятности;
- `StatsServiceTest` — формула uptime, счётчики статусов, пересечение периодов, валидация интервала;
- `DowntimeAggregatorTest` — склейка подряд идущих ошибок, закрытие периода по `UP`, идемпотентность.

Всего 14 тестов; `mvn test` завершается без внешней БД и без обращений к OpenF1.

Сборка без тестов:

```bash
mvn clean package -DskipTests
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
│   └── static          # index.html, css, js
├── src/test            # JUnit 5 + H2
├── schema.sql          # DDL и начальные данные MySQL
├── docker-compose.yml  # MySQL + приложение
├── Dockerfile          # многоэтапная сборка
├── pom.xml
├── f1_architecture.drawio
└── README.md
```

---

## Настройки

| Переменная / свойство | По умолчанию | Назначение |
|---|---|---|
| `SPRING_DATASOURCE_URL` | `jdbc:mysql://localhost:3306/f1_db...` | URL MySQL |
| `SPRING_DATASOURCE_USERNAME` | `root` | Пользователь БД |
| `SPRING_DATASOURCE_PASSWORD` | `root` | Пароль БД |
| `SERVER_PORT` | `8080` | Порт приложения |
| `ADMIN_PASSWORD` | `admin123` | Пароль администратора при первом запуске |
| `API_PASSWORD` | `api123` | Пароль API-пользователя при первом запуске |
| `app.monitoring.poll-interval-ms` | `60000` | Период пробуждения планировщика |
| `app.monitoring.request-timeout-sec` | `15` | Таймаут HTTP-запроса |
| `app.openf1.refresh-interval-ms` | `300000` | Период обновления standings |
| `app.scheduling.enabled` | `true` | Включение `@Scheduled` |

---

## Troubleshooting

**Приложение не подключается к MySQL.**  
Проверьте, что MySQL запущен, база `f1_db` создана и применён `schema.sql`. В Docker используется хост `mysql` (задаётся в `docker-compose.yml`), локально — `localhost`.

**`401 Unauthorized` на `/api/stats/**`.**  
Передайте Basic Auth: `curl -u admin:admin123 ...` или `-u api:api123 ...`.

**`403 Forbidden` на `/api/admin/**`.**  
Пользователь `api` не имеет роли `ADMIN`; используйте `admin`.

**Нет данных в статистике.**  
Проверьте, что приложения активны (`is_active = 1`), а планировщик включён. Первый опрос выполняется сразу после старта; при `check_interval_sec = 300` следующие — через 5 минут.

**Изменил `schema.sql`, но контейнер его не применяет.**  
Init-скрипты MySQL выполняются только при создании пустого volume. Выполните `docker compose down -v` и запустите снова.

**Ошибка `Communications link failure` в тестах.**  
Тесты должны использовать H2 из `src/test/resources/application.properties`; убедитесь, что файл не переопределён.

---

## Автор

Файзулов Руслан Ринатович
Учебная практика ПМ.11, группа 9-ПРГ401, 2026 г.
https://github.com/GaBBiChip/monitoring-service
