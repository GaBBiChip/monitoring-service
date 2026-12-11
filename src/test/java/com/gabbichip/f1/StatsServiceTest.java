package com.gabbichip.f1;

import com.gabbichip.f1.service.StatsService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
public class StatsServiceTest {

    @Autowired
    private StatsService statsService;

    @Test
    public void testUptimeFormulaAndCounters() {
        LocalDateTime from = LocalDateTime.of(2026, 12, 8, 9, 0);
        LocalDateTime to = LocalDateTime.of(2026, 12, 8, 11, 0);

        Map<String, Object> uptime = statsService.getUptime(from, to, 1);

        assertEquals(5L, ((Number) uptime.get("total_checks")).longValue());
        assertEquals(3L, ((Number) uptime.get("up_count")).longValue());
        assertEquals(1L, ((Number) uptime.get("down_count")).longValue());
        assertEquals(1L, ((Number) uptime.get("error_count")).longValue());
        assertEquals(600L, ((Number) uptime.get("downtime_seconds")).longValue());
        // (7200 - 600) / 7200 * 100 = 91.67
        assertEquals(91.67, ((Number) uptime.get("uptime_percent")).doubleValue(), 0.01);
        // 3 успешные проверки из 5 = 60%
        assertEquals(60.0, ((Number) uptime.get("checks_uptime_percent")).doubleValue(), 0.01);
    }

    @Test
    public void testDowntimesOverlapRequestedWindow() {
        LocalDateTime from = LocalDateTime.of(2026, 12, 8, 10, 5);
        LocalDateTime to = LocalDateTime.of(2026, 12, 8, 10, 7);

        List<Map<String, Object>> periods = statsService.getDowntimes(from, to, 1);

        assertEquals(1, periods.size());
        assertEquals("OpenF1 API", periods.get(0).get("app_name"));
        assertEquals(false, periods.get(0).get("ongoing"));
        assertEquals(600L, ((Number) periods.get(0).get("duration_sec")).longValue());
    }

    @Test
    public void testInvalidPeriodRejected() {
        LocalDateTime from = LocalDateTime.of(2026, 12, 8, 11, 0);
        LocalDateTime to = LocalDateTime.of(2026, 12, 8, 10, 0);
        assertThrows(IllegalArgumentException.class,
                () -> statsService.getUptime(from, to, null));
    }
}
