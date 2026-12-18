package com.gabbichip.f1.config;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/**
 * Создаёт учётные записи по умолчанию при первом запуске.
 * В БД попадает только BCrypt-хэш пароля, а не сам пароль.
 */
@Component
public class DataInitializer implements CommandLineRunner {

    private static final Logger log = LoggerFactory.getLogger(DataInitializer.class);

    private final JdbcTemplate jdbcTemplate;
    private final PasswordEncoder passwordEncoder;

    @Value("${app.security.admin-password:admin123}")
    private String adminPassword;

    @Value("${app.security.api-password:api123}")
    private String apiPassword;

    public DataInitializer(JdbcTemplate jdbcTemplate, PasswordEncoder passwordEncoder) {
        this.jdbcTemplate = jdbcTemplate;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    public void run(String... args) {
        createIfMissing("admin", adminPassword, "ADMIN");
        createIfMissing("api", apiPassword, "API");
    }

    private void createIfMissing(String username, String rawPassword, String role) {
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM users WHERE username = ?", Integer.class, username);
        if (count != null && count > 0) {
            return;
        }
        jdbcTemplate.update(
                "INSERT INTO users (username, password_hash, role, enabled) VALUES (?, ?, ?, TRUE)",
                username, passwordEncoder.encode(rawPassword), role);
        log.info("Создан пользователь '{}' с ролью {}", username, role);
    }
}
