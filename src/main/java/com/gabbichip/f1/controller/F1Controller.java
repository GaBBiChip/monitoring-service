package com.gabbichip.f1.controller;

import com.gabbichip.f1.model.PilotStanding;
import com.gabbichip.f1.service.OpenF1Service;
import com.gabbichip.f1.service.StandingsService;
import com.gabbichip.f1.service.StatsService;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class F1Controller {

    private final StandingsService standingsService;
    private final OpenF1Service openF1Service;
    private final StatsService statsService;

    public F1Controller(StandingsService standingsService,
                        OpenF1Service openF1Service,
                        StatsService statsService) {
        this.standingsService = standingsService;
        this.openF1Service = openF1Service;
        this.statsService = statsService;
    }

    @GetMapping("/standings")
    public List<PilotStanding> getStandings() {
        return standingsService.getAllStandings();
    }

    @GetMapping("/probability")
    public ResponseEntity<Map<String, Object>> getProbability(@RequestParam String driver) {
        double probability = standingsService.calculateProbability(driver);
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("driver", driver);
        response.put("probability", probability);
        if (probability < 0) {
            response.put("error", "Пилот не найден");
            return ResponseEntity.status(HttpStatus.NOT_FOUND).body(response);
        }
        return ResponseEntity.ok(response);
    }

    @GetMapping("/last-race")
    public ResponseEntity<Map<String, Object>> getLastRace() {
        Map<String, Object> response = new LinkedHashMap<>();
        try {
            List<Map<String, Object>> results = openF1Service.getLastRaceResults();
            response.put("success", true);
            response.put("results", results);
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            response.put("success", false);
            response.put("error", e.getMessage());
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).body(response);
        }
    }

    @PostMapping("/update")
    public ResponseEntity<Map<String, Object>> triggerUpdate() {
        Map<String, Object> response = new LinkedHashMap<>();
        try {
            openF1Service.updateStandings();
            response.put("status", "success");
            response.put("message", "База данных обновлена");
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            response.put("status", "error");
            response.put("message", "Ошибка: " + e.getMessage());
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).body(response);
        }
    }

    @GetMapping("/stats/uptime")
    public Map<String, Object> getUptime(
            @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime from,
            @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime to,
            @RequestParam(required = false) Integer appId) {
        return statsService.getUptime(from, to, appId);
    }

    @GetMapping("/stats/downtimes")
    public List<Map<String, Object>> getDowntimes(
            @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime from,
            @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime to,
            @RequestParam(required = false) Integer appId) {
        return statsService.getDowntimes(from, to, appId);
    }
}
