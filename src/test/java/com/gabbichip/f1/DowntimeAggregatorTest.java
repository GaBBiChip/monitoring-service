package com.gabbichip.f1;

import com.gabbichip.f1.service.DowntimeAggregator;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
public class DowntimeAggregatorTest {

    @Autowired
    private DowntimeAggregator downtimeAggregator;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    public void testContiguousFailuresAreMergedAndRecoveryClosesPeriod() {
        downtimeAggregator.aggregateForApp(2);

        List<Map<String, Object>> periods = jdbcTemplate.queryForList(
                "SELECT start_time, end_time, duration_sec FROM downtime_periods " +
                        "WHERE app_id = 2 ORDER BY start_time");

        assertEquals(2, periods.size());

        Map<String, Object> first = periods.get(0);
        assertEquals(LocalDateTime.of(2026, 12, 8, 8, 5),
                ((Timestamp) first.get("start_time")).toLocalDateTime());
        assertEquals(LocalDateTime.of(2026, 12, 8, 8, 15),
                ((Timestamp) first.get("end_time")).toLocalDateTime());
        assertEquals(600, ((Number) first.get("duration_sec")).intValue());

        Map<String, Object> second = periods.get(1);
        assertEquals(LocalDateTime.of(2026, 12, 8, 8, 20),
                ((Timestamp) second.get("start_time")).toLocalDateTime());
        assertNull(second.get("end_time"), "Незакрытый период должен иметь end_time = NULL");
        assertNull(second.get("duration_sec"));
    }

    @Test
    public void testAggregationIsIdempotent() {
        downtimeAggregator.aggregateForApp(2);
        downtimeAggregator.aggregateForApp(2);

        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM downtime_periods WHERE app_id = 2", Integer.class);
        assertEquals(2, count);
    }
}
