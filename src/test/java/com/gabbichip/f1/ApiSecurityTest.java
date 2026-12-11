package com.gabbichip.f1;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
public class ApiSecurityTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    public void publicEndpointsAreAvailableWithoutAuth() throws Exception {
        mockMvc.perform(get("/api/standings"))
                .andExpect(status().isOk());
    }

    @Test
    public void statsRequireAuthentication() throws Exception {
        mockMvc.perform(get("/api/stats/uptime")
                        .param("from", "2026-12-08T09:00:00")
                        .param("to", "2026-12-08T11:00:00"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    public void apiUserCanReadStatsButCannotManageApps() throws Exception {
        mockMvc.perform(get("/api/stats/uptime")
                        .param("from", "2026-12-08T09:00:00")
                        .param("to", "2026-12-08T11:00:00")
                        .with(httpBasic("api", "api123")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.uptime_percent").value(91.67));

        mockMvc.perform(post("/api/admin/apps")
                        .with(httpBasic("api", "api123"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"name\":\"Forbidden\",\"url\":\"https://example.com/health\"}"))
                .andExpect(status().isForbidden());
    }

    @Test
    public void adminCanCreateValidateAndDeleteApp() throws Exception {
        String body = "{\"name\":\"Security Test API\",\"url\":\"https://example.com/actuator/health\",\"checkIntervalSec\":60}";

        String response = mockMvc.perform(post("/api/admin/apps")
                        .with(httpBasic("admin", "admin123"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.status").value("success"))
                .andExpect(jsonPath("$.app.name").value("Security Test API"))
                .andReturn().getResponse().getContentAsString();

        int id = com.jayway.jsonpath.JsonPath.read(response, "$.app.id");

        mockMvc.perform(delete("/api/admin/apps/" + id)
                        .with(httpBasic("admin", "admin123")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("success"));

        mockMvc.perform(post("/api/admin/apps")
                        .with(httpBasic("admin", "admin123"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"name\":\"Bad URL\",\"url\":\"ftp://example.com\"}"))
                .andExpect(status().isBadRequest());
    }
}
