package com.gabbichip.f1.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Service
public class DowntimeAggregator {

    private final JdbcTemplate jdbcTemplate;

    public DowntimeAggregator(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /**
     * Пересчитывает периоды недоступности приложения по истории health_checks.
     * Подряд идущие проверки со статусом DOWN/ERROR склеиваются в один интервал.
     * Интервал закрывается временем первой успешной проверки (UP). Если после
     * последней ошибки успешной проверки ещё не было, end_time остаётся NULL.
     *
     * Метод идемпотентен: старые периоды удаляются и строятся заново.
     */
    @Transactional
    public void aggregateForApp(int appId) {
        List<Map<String, Object>> checks = jdbcTemplate.queryForList(
                "SELECT check_time, status, error_message FROM health_checks " +
                        "WHERE app_id = ? ORDER BY check_time, id",
                appId);

        jdbcTemplate.update("DELETE FROM downtime_periods WHERE app_id = ?", appId);

        LocalDateTime start = null;
        String reason = null;

        for (Map<String, Object> row : checks) {
            LocalDateTime checkTime = toLocalDateTime(row.get("check_time"));
            String status = (String) row.get("status");
            boolean failing = !"UP".equalsIgnoreCase(status);

            if (failing && start == null) {
                start = checkTime;
                String error = (String) row.get("error_message");
                reason = status + (error == null ? "" : ": " + error);
                if (reason.length() > 255) {
                    reason = reason.substring(0, 255);
                }
            } else if (!failing && start != null) {
                insertPeriod(appId, start, checkTime, reason);
                start = null;
                reason = null;
            }
        }

        // Недоступность продолжается на момент последней проверки.
        if (start != null) {
            insertPeriod(appId, start, null, reason);
        }
    }

    private void insertPeriod(int appId, LocalDateTime start, LocalDateTime end, String reason) {
        Integer duration = end == null ? null : (int) Duration.between(start, end).getSeconds();
        jdbcTemplate.update(
                "INSERT INTO downtime_periods (app_id, start_time, end_time, reason, duration_sec) " +
                        "VALUES (?, ?, ?, ?, ?)",
                appId, start, end, reason, duration);
    }

    private LocalDateTime toLocalDateTime(Object value) {
        if (value instanceof Timestamp timestamp) {
            return timestamp.toLocalDateTime();
        }
        if (value instanceof LocalDateTime dateTime) {
            return dateTime;
        }
        throw new IllegalArgumentException("Неожиданный тип даты: " + value);
    }
}
