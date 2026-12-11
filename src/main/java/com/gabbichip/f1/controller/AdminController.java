package com.gabbichip.f1.controller;

import com.gabbichip.f1.model.App;
import com.gabbichip.f1.service.AppService;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/admin/apps")
public class AdminController {

    private final AppService appService;

    public AdminController(AppService appService) {
        this.appService = appService;
    }

    /**
     * POST /api/admin/apps — добавление приложения.
     * 201 — создано, 400 — неверные данные, 409 — имя уже занято.
     */
    @PostMapping
    public ResponseEntity<Map<String, Object>> addApp(@RequestBody Map<String, Object> body) {
        String name = asString(body.get("name"));
        String url = asString(body.get("url"));

        if (name == null || name.isBlank() || url == null || url.isBlank()) {
            return error(HttpStatus.BAD_REQUEST, "Поля name и url обязательны");
        }
        if (name.length() > 100 || url.length() > 500) {
            return error(HttpStatus.BAD_REQUEST, "name не длиннее 100, url не длиннее 500 символов");
        }
        if (!url.startsWith("http://") && !url.startsWith("https://")) {
            return error(HttpStatus.BAD_REQUEST, "url должен начинаться с http:// или https://");
        }

        int interval;
        Object intervalValue = body.get("checkIntervalSec");
        if (intervalValue == null) {
            interval = 300;
        } else if (intervalValue instanceof Number number) {
            interval = number.intValue();
        } else {
            return error(HttpStatus.BAD_REQUEST, "checkIntervalSec должен быть числом");
        }
        if (interval < 30) {
            return error(HttpStatus.BAD_REQUEST, "checkIntervalSec должен быть не меньше 30 секунд");
        }

        try {
            App app = appService.addApp(name.trim(), url.trim(), interval);
            Map<String, Object> response = new LinkedHashMap<>();
            response.put("status", "success");
            response.put("app", app);
            return ResponseEntity.status(HttpStatus.CREATED).body(response);
        } catch (DataIntegrityViolationException e) {
            return error(HttpStatus.CONFLICT, "Приложение с именем '" + name + "' уже существует");
        }
    }

    /**
     * GET /api/admin/apps — список всех приложений.
     */
    @GetMapping
    public List<App> getApps() {
        return appService.getAllApps();
    }

    /**
     * DELETE /api/admin/apps/{id} — удаление приложения.
     */
    @DeleteMapping("/{id}")
    public ResponseEntity<Map<String, Object>> deleteApp(@PathVariable int id) {
        boolean deleted = appService.deleteApp(id);
        if (!deleted) {
            return error(HttpStatus.NOT_FOUND, "Приложение не найдено");
        }
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("status", "success");
        response.put("message", "Приложение удалено");
        return ResponseEntity.ok(response);
    }

    /**
     * POST /api/admin/apps/{id}/toggle — включить/выключить приложение.
     */
    @PostMapping("/{id}/toggle")
    public ResponseEntity<Map<String, Object>> toggleApp(@PathVariable int id) {
        boolean toggled = appService.toggleApp(id);
        if (!toggled) {
            return error(HttpStatus.NOT_FOUND, "Приложение не найдено");
        }
        App app = appService.getAppById(id);
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("status", "success");
        response.put("app", app);
        return ResponseEntity.ok(response);
    }

    private String asString(Object value) {
        return value instanceof String ? (String) value : null;
    }

    private ResponseEntity<Map<String, Object>> error(HttpStatus status, String message) {
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("status", "error");
        response.put("message", message);
        return ResponseEntity.status(status).body(response);
    }
}
