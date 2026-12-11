package com.gabbichip.f1.service;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

@Service
public class OpenF1Service {

    private static final Logger log = LoggerFactory.getLogger(OpenF1Service.class);

    private static final long REQUEST_DELAY_MS = 800;
    private static final long RETRY_DELAY_MS = 5000;
    private static final int MAX_RETRIES = 3;
    private static final int MAX_SCANNED_RACES = 16;
    private static final String SESSIONS_URL =
            "https://api.openf1.org/v1/sessions?session_type=Race&session_key=latest";

    private final CacheService cacheService;
    private final JdbcTemplate jdbcTemplate;
    private final TransactionTemplate transactionTemplate;
    private final HttpClient httpClient;

    public OpenF1Service(CacheService cacheService,
                         JdbcTemplate jdbcTemplate,
                         PlatformTransactionManager transactionManager) {
        this.cacheService = cacheService;
        this.jdbcTemplate = jdbcTemplate;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();
    }

    /**
     * Периодическое обновление турнирной таблицы. Проверка доступности
     * выполняется отдельно в HealthCheckService по записям таблицы apps,
     * поэтому здесь health_checks не пишутся.
     */
    @Scheduled(fixedDelayString = "${app.openf1.refresh-interval-ms:300000}", initialDelayString = "60000")
    public void scheduledStandingsRefresh() {
        log.info("Cron: обновление турнирной таблицы OpenF1");
        try {
            updateStandings();
        } catch (Exception e) {
            log.warn("Не удалось обновить турнирную таблицу: {}", e.getMessage());
        }
    }

    // ===== Результаты последней гонки =====
    public List<Map<String, Object>> getLastRaceResults() throws Exception {
        List<Map<String, Object>> cached = cacheService.getLastRaceCache();
        if (cached != null) {
            return cached;
        }

        String sessionsJson = fetch(SESSIONS_URL);
        JsonArray sessions = JsonParser.parseString(sessionsJson).getAsJsonArray();
        if (sessions.isEmpty()) {
            return List.of();
        }

        JsonObject lastSession = sessions.get(0).getAsJsonObject();
        int sessionKey = lastSession.get("session_key").getAsInt();
        String location = safeString(lastSession, "location", "Unknown");
        String country = safeString(lastSession, "country_name", "");
        String raceName = location + (country.isEmpty() ? "" : ", " + country);

        String positionsJson = fetch("https://api.openf1.org/v1/position?session_key=" + sessionKey);
        JsonArray positions = JsonParser.parseString(positionsJson).getAsJsonArray();

        Map<Integer, Integer> finalPositions = new LinkedHashMap<>();
        for (JsonElement p : positions) {
            JsonObject pos = p.getAsJsonObject();
            if (!pos.has("driver_number") || !pos.has("position")) {
                continue;
            }
            finalPositions.put(pos.get("driver_number").getAsInt(), pos.get("position").getAsInt());
        }

        Map<Integer, JsonObject> driverMap = new HashMap<>();
        fillDriverMap(driverMap, sessionKey);

        List<Map<String, Object>> results = finalPositions.entrySet().stream()
                .sorted(Map.Entry.comparingByValue())
                .map(entry -> {
                    JsonObject d = driverMap.get(entry.getKey());
                    Map<String, Object> r = new HashMap<>();
                    r.put("position", entry.getValue());
                    r.put("driver", d != null ? safeString(d, "full_name", "Pilot #" + entry.getKey())
                            : "Pilot #" + entry.getKey());
                    r.put("team", d != null ? safeString(d, "team_name", "Unknown") : "Unknown");
                    return r;
                })
                .collect(Collectors.toList());

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("raceName", raceName);
        metadata.put("location", location);
        metadata.put("sessionKey", sessionKey);
        results.add(0, metadata);

        cacheService.setLastRaceCache(results);
        return results;
    }

    // ===== Полное обновление standings =====
    public void updateStandings() throws Exception {
        log.info("Начало обновления standings");

        String standingsJson = fetch("https://api.openf1.org/v1/championship_drivers?session_key=latest");
        JsonArray standings = JsonParser.parseString(standingsJson).getAsJsonArray();
        if (standings.isEmpty()) {
            log.warn("Ответ championship_drivers пуст, обновление пропущено");
            return;
        }
        int sessionKey = standings.get(0).getAsJsonObject().get("session_key").getAsInt();

        Map<Integer, JsonObject> driverMap = new HashMap<>();
        fillDriverMap(driverMap, sessionKey);
        int year = resolveYear(sessionKey);

        Set<Integer> missing = new HashSet<>();
        for (JsonElement e : standings) {
            int num = e.getAsJsonObject().get("driver_number").getAsInt();
            if (!driverMap.containsKey(num)) {
                missing.add(num);
            }
        }

        if (!missing.isEmpty()) {
            log.info("Не хватает имён для {} пилотов — поиск в гонках сезона {}", missing.size(), year);
            JsonArray races = JsonParser.parseString(
                    fetch("https://api.openf1.org/v1/sessions?year=" + year + "&session_type=Race")).getAsJsonArray();
            int scanned = 0;
            for (int i = 0; i < races.size() && !missing.isEmpty() && scanned < MAX_SCANNED_RACES; i++) {
                JsonObject s = races.get(i).getAsJsonObject();
                if (!s.has("session_key")) {
                    continue;
                }
                int sk = s.get("session_key").getAsInt();
                if (sk == sessionKey) {
                    continue;
                }
                scanned++;
                try {
                    fillDriverMap(driverMap, sk);
                } catch (Exception ex) {
                    log.warn("Пропущена сессия {}", sk);
                }
                missing.removeIf(driverMap::containsKey);
            }
        }

        List<Object[]> rows = new ArrayList<>();
        for (JsonElement e : standings) {
            JsonObject st = e.getAsJsonObject();
            int num = st.get("driver_number").getAsInt();
            int points = (int) Math.round(st.get("points_current").getAsDouble());
            JsonObject d = driverMap.get(num);
            String name = d != null
                    ? (safeString(d, "first_name", "?") + " " + safeString(d, "last_name", "")).trim()
                    : "Pilot #" + num;
            String team = d != null ? safeString(d, "team_name", "Unknown") : "Unknown";
            rows.add(new Object[]{name, points, String.valueOf(num), team});
        }
        log.info("Готово к записи: {} пилотов", rows.size());

        transactionTemplate.executeWithoutResult(status -> {
            jdbcTemplate.update("DELETE FROM standings");
            jdbcTemplate.batchUpdate(
                    "INSERT INTO standings (name, points, number, team) VALUES (?, ?, ?, ?)",
                    rows,
                    Math.max(1, rows.size()),
                    (ps, row) -> {
                        ps.setString(1, (String) row[0]);
                        ps.setInt(2, (Integer) row[1]);
                        ps.setString(3, (String) row[2]);
                        ps.setString(4, (String) row[3]);
                    });
        });

        cacheService.clearAll();
        log.info("Турнирная таблица обновлена");
    }

    private void fillDriverMap(Map<Integer, JsonObject> map, int sessionKey) throws Exception {
        JsonArray drivers = JsonParser.parseString(
                fetch("https://api.openf1.org/v1/drivers?session_key=" + sessionKey)).getAsJsonArray();
        for (JsonElement e : drivers) {
            JsonObject d = e.getAsJsonObject();
            if (d.has("driver_number")) {
                map.putIfAbsent(d.get("driver_number").getAsInt(), d);
            }
        }
    }

    private int resolveYear(int sessionKey) throws Exception {
        JsonArray sessions = JsonParser.parseString(
                fetch("https://api.openf1.org/v1/sessions?session_key=" + sessionKey)).getAsJsonArray();
        if (!sessions.isEmpty() && sessions.get(0).getAsJsonObject().has("year")) {
            return sessions.get(0).getAsJsonObject().get("year").getAsInt();
        }
        return 2026;
    }

    private String safeString(JsonObject obj, String key, String fallback) {
        if (!obj.has(key) || obj.get(key).isJsonNull()) {
            return fallback;
        }
        return obj.get(key).getAsString();
    }

    private String fetch(String url) throws Exception {
        Thread.sleep(REQUEST_DELAY_MS);
        int attempt = 0;
        while (true) {
            attempt++;
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(url))
                    .timeout(Duration.ofSeconds(30))
                    .GET()
                    .build();
            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
            int code = response.statusCode();
            if (code >= 200 && code < 300) {
                return response.body();
            }
            if ((code == 429 || code >= 500) && attempt <= MAX_RETRIES) {
                log.info("HTTP {} — повтор {}/{}", code, attempt, MAX_RETRIES);
                Thread.sleep(RETRY_DELAY_MS);
                continue;
            }
            throw new RuntimeException("HTTP " + code + " для URL: " + url);
        }
    }
}
