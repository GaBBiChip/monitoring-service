package com.gabbichip.f1;

import com.gabbichip.f1.model.App;
import com.gabbichip.f1.service.AppService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
public class AppServiceTest {

    @Autowired
    private AppService appService;

    @Test
    public void testGetAllApps() {
        List<App> apps = appService.getAllApps();
        assertNotNull(apps);
        assertFalse(apps.isEmpty(), "Должно быть хотя бы одно приложение (OpenF1)");
    }

    @Test
    public void testAddAndGetApp() {
        App app = appService.addApp("Test API", "https://example.com/health", 60);
        assertNotNull(app);
        assertTrue(app.getId() > 0);
        assertEquals("Test API", app.getName());

        // Удаляем тестовое приложение
        appService.deleteApp(app.getId());
    }
}