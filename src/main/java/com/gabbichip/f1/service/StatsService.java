package com.gabbichip.f1.service;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class StatsService {

    private final JdbcTemplate jdbcTemplate;

    public StatsService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    /**
     * Статистика доступности за период.
     *
     * uptime_percent рассчитывается по формуле из задания:
     *   (Общее время - Время недоступности) / Общее время * 100.
     * Время недоступности берётся из агрегированной таблицы downtime_periods,
     * периоды обрезаются границами запрошенного интервала.
     *
     * Дополнительно возвращается checks_uptime_percent — доля успешных проверок,
     * что удобно для экспресс-анализа.
     */
    public Map<String, Object> getUptime(LocalDateTime from, LocalDateTime to, Integer appId) {
        validatePeriod(from, to);

        long windowSeconds = Duration.between(from, to).getSeconds();

        String countSql = "SELECT COUNT(*) AS total, " +
                "SUM(CASE WHEN status = 'UP' THEN 1 ELSE 0 END) AS up_count, " +
                "SUM(CASE WHEN status = 'DOWN' THEN 1 ELSE 0 END) AS down_count, " +
                "SUM(CASE WHEN status = 'ERROR' THEN 1 ELSE 0 END) AS error_count " +
                "FROM health_checks WHERE check_time BETWEEN ? AND ?";
        Map<String, Object> counts;
        if (appId != null) {
            counts = jdbcTemplate.queryForMap(countSql + " AND app_id = ?", from, to, appId);
        } else {
            counts = jdbcTemplate.queryForMap(countSql, from, to);
        }

        long total = toLong(counts.get("total"));
        long up = toLong(counts.get("up_count"));
        long down = toLong(counts.get("down_count"));
        long error = toLong(counts.get("error_count"));

        long downtimeSeconds = calculateDowntimeSeconds(from, to, appId);
        double uptime = total == 0 ? 0.0
                : Math.max(0.0, (double) (windowSeconds - downtimeSeconds) / windowSeconds * 100.0);
        double checksUptime = total == 0 ? 0.0 : (double) up / total * 100.0;

        Map<String, Object> result = new HashMap<>();
        result.put("from", from.toString());
        result.put("to", to.toString());
        result.put("window_seconds", windowSeconds);
        result.put("downtime_seconds", downtimeSeconds);
        result.put("uptime_percent", round(uptime));
        result.put("checks_uptime_percent", round(checksUptime));
        result.put("total_checks", total);
        result.put("up_count", up);
        result.put("down_count", down);
        result.put("error_count", error);
        return result;
    }

    /**
     * Периоды недоступности, пересекающиеся с запрошенным интервалом.
     * Для незакрытого периода end_time рассчитывается как текущий момент,
     * а признак ongoing = true.
     */
    public List<Map<String, Object>> getDowntimes(LocalDateTime from, LocalDateTime to, Integer appId) {
        validatePeriod(from, to);

        String sql = "SELECT dp.start_time, dp.end_time, dp.reason, dp.duration_sec, a.name AS app_name " +
                "FROM downtime_periods dp JOIN apps a ON dp.app_id = a.id " +
                "WHERE dp.start_time <= ? AND (dp.end_time IS NULL OR dp.end_time >= ?)";
        List<Map<String, Object>> rows;
        if (appId != null) {
            rows = jdbcTemplate.queryForList(sql + " AND dp.app_id = ? ORDER BY dp.start_time DESC",
                    to, from, appId);
        } else {
            rows = jdbcTemplate.queryForList(sql + " ORDER BY dp.start_time DESC", to, from);
        }

        LocalDateTime now = LocalDateTime.now();
        for (Map<String, Object> row : rows) {
            LocalDateTime start = toLocalDateTime(row.get("start_time"));
            Object endValue = row.get("end_time");
            LocalDateTime end = endValue == null ? now : toLocalDateTime(endValue);
            boolean ongoing = endValue == null;

            row.put("start_time", start.toString());
            row.put("end_time", endValue == null ? null : end.toString());
            row.put("ongoing", ongoing);
            row.put("duration_sec", Math.max(0, Duration.between(start, end).getSeconds()));
        }
        return rows;
    }

    private long calculateDowntimeSeconds(LocalDateTime from, LocalDateTime to, Integer appId) {
        String sql = "SELECT start_time, end_time FROM downtime_periods " +
                "WHERE start_time <= ? AND (end_time IS NULL OR end_time >= ?)";
        List<Map<String, Object>> periods;
        if (appId != null) {
            periods = jdbcTemplate.queryForList(sql + " AND app_id = ?", to, from, appId);
        } else {
            periods = jdbcTemplate.queryForList(sql, to, from);
        }

        LocalDateTime now = LocalDateTime.now();
        long downtime = 0;
        for (Map<String, Object> row : periods) {
            LocalDateTime start = toLocalDateTime(row.get("start_time"));
            Object endValue = row.get("end_time");
            LocalDateTime end = endValue == null ? now : toLocalDateTime(endValue);

            if (start.isBefore(from)) {
                start = from;
            }
            if (end.isAfter(to)) {
                end = to;
            }
            if (end.isAfter(start)) {
                downtime += Duration.between(start, end).getSeconds();
            }
        }
        return downtime;
    }

    private void validatePeriod(LocalDateTime from, LocalDateTime to) {
        if (from == null || to == null || !from.isBefore(to)) {
            throw new IllegalArgumentException("Параметры from и to обязательны, from должен быть раньше to");
        }
    }

    private long toLong(Object value) {
        return value == null ? 0L : ((Number) value).longValue();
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

    private double round(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
