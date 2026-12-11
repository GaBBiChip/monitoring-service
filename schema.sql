-- Схема БД для сервиса мониторинга F1 (вариант 1, ПМ.11)
-- СУБД: MySQL 8.4
-- Скрипт можно применять повторно: таблицы создаются с IF NOT EXISTS,
-- индексы объявлены внутри CREATE TABLE.

-- ============================================================
-- 1. Пользователи и роли (Basic Auth, пароли в виде BCrypt-хэшей)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'API',
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 2. Конфигурация наблюдаемых приложений
-- ============================================================
CREATE TABLE IF NOT EXISTS apps (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE,
    url VARCHAR(500) NOT NULL,
    check_interval_sec INT NOT NULL DEFAULT 300,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 3. История проверок доступности
-- ============================================================
CREATE TABLE IF NOT EXISTS health_checks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    app_id INT NOT NULL,
    check_time DATETIME NOT NULL,
    status VARCHAR(10) NOT NULL COMMENT 'UP | DOWN | ERROR',
    response_time_ms INT,
    error_message TEXT,
    source VARCHAR(50) NOT NULL DEFAULT 'HealthCheck',
    INDEX idx_health_app_time (app_id, check_time),
    INDEX idx_health_status (status),
    CONSTRAINT fk_health_app FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
);

-- ============================================================
-- 4. Агрегированные периоды недоступности
-- end_time = NULL означает, что недоступность ещё продолжается
-- ============================================================
CREATE TABLE IF NOT EXISTS downtime_periods (
    id INT PRIMARY KEY AUTO_INCREMENT,
    app_id INT NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NULL,
    reason VARCHAR(255),
    duration_sec INT NULL,
    INDEX idx_downtime_app (app_id),
    INDEX idx_downtime_time (start_time, end_time),
    CONSTRAINT fk_downtime_app FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
);

-- ============================================================
-- 5. Турнирная таблица пилотов (демонстрационные данные)
-- ============================================================
CREATE TABLE IF NOT EXISTS standings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    points INT NOT NULL DEFAULT 0,
    number VARCHAR(10),
    team VARCHAR(100)
);

-- Начальная конфигурация: две точки мониторинга OpenF1.
-- Пароли пользователей создаются приложением при первом запуске
-- (BCrypt-хэш нельзя записать в SQL-скрипт заранее).
INSERT INTO apps (name, url, check_interval_sec, is_active) VALUES
    ('OpenF1 API', 'https://api.openf1.org/v1/sessions?session_type=Race&session_key=latest', 300, 1),
    ('OpenF1 Drivers', 'https://api.openf1.org/v1/drivers?session_key=latest', 300, 1)
AS new
ON DUPLICATE KEY UPDATE url = new.url;
