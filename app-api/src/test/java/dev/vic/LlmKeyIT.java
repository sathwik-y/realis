package dev.vic;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.ObjectMapper;

/** A user can store and clear their bring-your-own LLM key; /me reports whether one is set, and the
 *  key value is never returned. Flyway applies V2 (the encrypted column). */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class LlmKeyIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>(
            DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres"));

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("vic.jwt-secret", () -> java.util.Base64.getEncoder().encodeToString(new byte[48]));
        r.add("vic.master-key", () -> java.util.Base64.getEncoder().encodeToString(new byte[32]));
    }

    @Autowired
    MockMvc mvc;
    @Autowired
    ObjectMapper json;

    @Test
    void storeClearAndReport() throws Exception {
        String token = signup("byok@example.com");

        mvc.perform(authed(get("/me"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.hasLlmKey").value(false));

        mvc.perform(authed(put("/me/llm-key").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("key", "sk-ant-api03-secret"))), token))
                .andExpect(status().isNoContent());

        mvc.perform(authed(get("/me"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.hasLlmKey").value(true));

        mvc.perform(authed(delete("/me/llm-key"), token)).andExpect(status().isNoContent());
        mvc.perform(authed(get("/me"), token))
                .andExpect(jsonPath("$.hasLlmKey").value(false));

        // blank key rejected by validation
        mvc.perform(authed(put("/me/llm-key").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("key", ""))), token))
                .andExpect(status().isBadRequest());
    }

    private String signup(String email) throws Exception {
        String body = mvc.perform(post("/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(
                                Map.of("email", email, "password", "password123"))))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return (String) json.readValue(body, Map.class).get("accessToken");
    }

    private MockHttpServletRequestBuilder authed(MockHttpServletRequestBuilder b, String token) {
        return b.header("Authorization", "Bearer " + token);
    }
}
