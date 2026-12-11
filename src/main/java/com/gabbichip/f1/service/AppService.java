package com.gabbichip.f1.service;

import com.gabbichip.f1.model.App;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Service;

import java.sql.PreparedStatement;
import java.time.LocalDateTime;
import java.util.List;

@Service
public class AppService {

    private final JdbcTemplate jdbcTemplate;

    public AppService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<App> getAllApps() {
        return jdbcTemplate.query(
                "SELECT id, name, url, check_interval_sec, is_active FROM apps ORDER BY id",
                (rs, rowNum) -> new App(
                        rs.getInt("id"),
                        rs.getString("name"),
                        rs.getString("url"),
                        rs.getInt("check_interval_sec"),
                        rs.getBoolean("is_active")
                )
        );
    }

    public App getAppById(int id) {
        List<App> apps = jdbcTemplate.query(
                "SELECT id, name, url, check_interval_sec, is_active FROM apps WHERE id = ?",
                (rs, rowNum) -> new App(
                        rs.getInt("id"),
                        rs.getString("name"),
                        rs.getString("url"),
                        rs.getInt("check_interval_sec"),
                        rs.getBoolean("is_active")
                ), id);
        return apps.isEmpty() ? null : apps.get(0);
    }

    public App addApp(String name, String url, int checkIntervalSec) {
        KeyHolder keyHolder = new GeneratedKeyHolder();
        jdbcTemplate.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO apps (name, url, check_interval_sec, is_active) VALUES (?, ?, ?, 1)",
                    new String[]{"id"});
            ps.setString(1, name);
            ps.setString(2, url);
            ps.setInt(3, checkIntervalSec);
            return ps;
        }, keyHolder);
        int newId = keyHolder.getKey().intValue();
        return getAppById(newId);
    }

    public boolean deleteApp(int id) {
        return jdbcTemplate.update("DELETE FROM apps WHERE id = ?", id) > 0;
    }

    public boolean toggleApp(int id) {
        return jdbcTemplate.update(
                "UPDATE apps SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE id = ?",
                id) > 0;
    }

    /**
     * Время последней проверки приложения или null, если проверок ещё не было.
     */
    public LocalDateTime getLastCheckTime(int appId) {
        return jdbcTemplate.queryForObject(
                "SELECT MAX(check_time) FROM health_checks WHERE app_id = ?",
                (rs, rowNum) -> rs.getObject(1, LocalDateTime.class), appId);
    }

    public List<App> getActiveApps() {
        return jdbcTemplate.query(
                "SELECT id, name, url, check_interval_sec, is_active FROM apps WHERE is_active = 1 ORDER BY id",
                (rs, rowNum) -> new App(
                        rs.getInt("id"),
                        rs.getString("name"),
                        rs.getString("url"),
                        rs.getInt("check_interval_sec"),
                        rs.getBoolean("is_active")
                )
        );
    }
}