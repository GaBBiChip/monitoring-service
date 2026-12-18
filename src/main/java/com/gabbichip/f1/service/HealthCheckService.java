package com.gabbichip.f1.service;

import com.gabbichip.f1.model.App;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.List;

@Service
public class HealthCheckService {

    private static final Logger log = LoggerFactory.getLogger(HealthCheckService.class);
    private static final int MAX_RETRIES = 2;

    private final JdbcTemplate jdbcTemplate;
    private final AppService appService;
    private final DowntimeAggregator downtimeAggregator;
    private final HttpClient httpClient;

    @Value("${app.monitoring.request-timeout-sec:15}")
    private int requestTimeoutSec;

    public HealthCheckService(JdbcTemplate jdbcTemplate,
                              AppService appService,
                              DowntimeAggregator downtimeAggregator) {
        this.jdbcTemplate = jdbcTemplate;
        this.appService = appService;
        this.downtimeAggregator = downtimeAggregator;
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();
    }

    /**
     * Планировщик просыпается каждую минуту и опрашивает только те приложения,
     * у которых истёк индивидуальный check_interval_sec.
     */
    @Scheduled(fixedDelayString = "${app.monitoring.poll-interval-ms:60000}")
    public void scheduledHealthCheck() {
        List<App> apps = appService.getActiveApps();
        if (apps.isEmpty()) {
            log.debug("Нет активных приложений для опроса");
            return;
        }

        LocalDateTime now = LocalDateTime.now();
        for (App app : apps) {
            int intervalSec = Math.max(30, app.getCheckIntervalSec());
            LocalDateTime lastCheck = appService.getLastCheckTime(app.getId());
            if (lastCheck != null && Duration.between(lastCheck, now).getSeconds() < intervalSec) {
                continue;
            }
            checkApp(app);
        }
    }

    /**
     * Одна проверка приложения. Публичный метод удобно вызывать вручную и в тестах.
     */
    public void checkApp(App app) {
        int appId = app.getId();
        String appName = app.getName();
        try {
            long startTime = System.currentTimeMillis();
            String response = fetchWithRetry(app.getUrl());
            int responseTime = (int) (System.currentTimeMillis() - startTime);

            String status = extractStatus(response);
            if ("DOWN".equals(status)) {
                saveHealthCheck(appId, status, responseTime, "Сервис вернул status=DOWN", "STATUS_DOWN");
                log.warn("{} → DOWN ({} ms)", appName, responseTime);
            } else if ("ERROR".equals(status)) {
                saveHealthCheck(appId, status, responseTime, "Неизвестное значение status в ответе", "INVALID_STATUS");
                log.warn("{} → ERROR: неизвестное значение status", appName);
            } else {
                saveHealthCheck(appId, status, responseTime, null, null);
                log.info("{} → UP ({} ms)", appName, responseTime);
            }
        } catch (Exception e) {
            String status = classifyError(e);
            String message = (e.getMessage() == null || e.getMessage().isBlank())
                    ? e.getClass().getSimpleName()
                    : e.getMessage();
            saveHealthCheck(appId, status, null, message, classifyErrorReason(e));
            log.warn("{} → {}: {}", appName, status, message);
        } finally {
            // Пересчитываем периоды недоступности после каждой проверки.
            downtimeAggregator.aggregateForApp(appId);
        }
    }

    /**
     * Сервис ответил HTTP-ошибкой 429/5xx — это DOWN.
     * Таймаут, отказ соединения и прочие сетевые ошибки — ERROR.
     */
    private String classifyError(Exception e) {
        if (e instanceof HttpStatusException httpError) {
            int code = httpError.statusCode;
            return (code == 429 || code >= 500) ? "DOWN" : "ERROR";
        }
        return "ERROR";
    }

    /**
     * Краткий машиночитаемый код причины сбоя для поля error_reason.
     */
    private String classifyErrorReason(Exception e) {
        if (e instanceof HttpStatusException httpError) {
            return "HTTP_" + httpError.statusCode;
        }
        if (e instanceof java.net.http.HttpTimeoutException) {
            return "TIMEOUT";
        }
        if (e instanceof java.io.IOException) {
            return "NETWORK";
        }
        return "UNEXPECTED";
    }

    /**
     * Разбирает тело ответа в формате Spring Boot Actuator: {"status":"UP"}.
     * Для обычных JSON-массивов (OpenF1) успешный HTTP 200 трактуется как UP.
     */
    private String extractStatus(String body) {
        if (body == null || body.isBlank()) {
            return "UP";
        }
        try {
            JsonElement root = JsonParser.parseString(body);
            if (root.isJsonObject()) {
                JsonObject object = root.getAsJsonObject();
                if (object.has("status") && !object.get("status").isJsonNull()) {
                    String status = object.get("status").getAsString();
                    if ("UP".equalsIgnoreCase(status)) {
                        return "UP";
                    }
                    if ("DOWN".equalsIgnoreCase(status) || "OUT_OF_SERVICE".equalsIgnoreCase(status)) {
                        return "DOWN";
                    }
                    return "ERROR";
                }
            }
        } catch (Exception ignored) {
            // Не JSON — считаем, что сервис доступен, раз ответил 200.
        }
        return "UP";
    }

    private void saveHealthCheck(int appId, String status, Integer responseTimeMs,
                                 String errorMessage, String errorReason) {
        jdbcTemplate.update(
                "INSERT INTO health_checks (app_id, check_time, status, response_time_ms, " +
                        "error_message, error_reason, source) " +
                        "VALUES (?, ?, ?, ?, ?, ?, 'HealthCheck')",
                appId, LocalDateTime.now(), status, responseTimeMs, errorMessage, errorReason);
    }

    private String fetchWithRetry(String url) throws Exception {
        int attempt = 0;
        while (true) {
            attempt++;
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(url))
                    .timeout(Duration.ofSeconds(requestTimeoutSec))
                    .GET()
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            int code = response.statusCode();
            if (code >= 200 && code < 300) {
                return response.body();
            }
            if ((code == 429 || code >= 500) && attempt <= MAX_RETRIES) {
                log.info("HTTP {} при опросе {} — повтор {}/{}", code, url, attempt, MAX_RETRIES);
                Thread.sleep(3000);
                continue;
            }
            throw new HttpStatusException(code, url);
        }
    }

    private static class HttpStatusException extends RuntimeException {
        private final int statusCode;

        private HttpStatusException(int statusCode, String url) {
            super("HTTP " + statusCode + " для URL: " + url);
            this.statusCode = statusCode;
        }
    }
}
