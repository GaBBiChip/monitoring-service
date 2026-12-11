-- H2-схема для интеграционных тестов (режим MySQL)
DROP TABLE IF EXISTS downtime_periods;
DROP TABLE IF EXISTS health_checks;
DROP TABLE IF EXISTS standings;
DROP TABLE IF EXISTS apps;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(100) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'API',
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE apps (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE,
    url VARCHAR(500) NOT NULL,
    check_interval_sec INT NOT NULL DEFAULT 300,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE health_checks (
    id INT PRIMARY KEY AUTO_INCREMENT,
    app_id INT NOT NULL,
    check_time DATETIME NOT NULL,
    status VARCHAR(10) NOT NULL,
    response_time_ms INT,
    error_message TEXT,
    source VARCHAR(50) NOT NULL DEFAULT 'HealthCheck',
    CONSTRAINT fk_health_app FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
);

CREATE INDEX idx_health_app_time ON health_checks(app_id, check_time);
CREATE INDEX idx_health_status ON health_checks(status);

CREATE TABLE downtime_periods (
    id INT PRIMARY KEY AUTO_INCREMENT,
    app_id INT NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NULL,
    reason VARCHAR(255),
    duration_sec INT NULL,
    CONSTRAINT fk_downtime_app FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE
);

CREATE INDEX idx_downtime_app ON downtime_periods(app_id);
CREATE INDEX idx_downtime_time ON downtime_periods(start_time, end_time);

CREATE TABLE standings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    points INT NOT NULL DEFAULT 0,
    number VARCHAR(10),
    team VARCHAR(100)
);
