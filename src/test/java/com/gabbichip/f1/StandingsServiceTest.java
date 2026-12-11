package com.gabbichip.f1;

import com.gabbichip.f1.model.PilotStanding;
import com.gabbichip.f1.service.StandingsService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
public class StandingsServiceTest {

    @Autowired
    private StandingsService standingsService;

    @Test
    public void testGetAllStandings() {
        List<PilotStanding> standings = standingsService.getAllStandings();
        assertNotNull(standings);
        assertFalse(standings.isEmpty());
    }

    @Test
    public void testCalculateProbabilityKnownDriver() {
        double probability = standingsService.calculateProbability("Max Verstappen");
        assertTrue(probability >= 0 && probability <= 100,
                "Вероятность должна быть в диапазоне 0-100");
    }

    @Test
    public void testCalculateProbabilityUnknownDriver() {
        double probability = standingsService.calculateProbability("Nonexistent Driver XYZ");
        assertEquals(-1.0, probability, "Для неизвестного пилота должно быть -1.0");
    }
}