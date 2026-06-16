package dev.vic;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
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

/** Named multi-key BYO LLM management: add (provider auto-detected, default model, masked), list
 *  (never the raw key), activate/deactivate (which drives /me hasLlmKey), and delete. Flyway applies
 *  V1–V3 (the user_llm_keys table). */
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
    void addListActivateDelete() throws Exception {
        String token = signup("byok@example.com");

        mvc.perform(authed(get("/me"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.hasLlmKey").value(false));

        // add an Anthropic key — provider auto-detected, default model, masked, never echoed raw.
        String created = mvc.perform(authed(post("/me/llm-keys").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(
                                Map.of("name", "claude", "key", "sk-ant-api03-secret"))), token))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.provider").value("anthropic"))
                .andExpect(jsonPath("$.model").value("claude-opus-4-8"))
                .andExpect(jsonPath("$.isActive").value(true))
                .andExpect(jsonPath("$.maskedKey", not(containsString("api03"))))
                .andExpect(jsonPath("$.key").doesNotExist())
                .andReturn().getResponse().getContentAsString();
        String claudeId = (String) json.readValue(created, Map.class).get("id");

        mvc.perform(authed(get("/me"), token))
                .andExpect(jsonPath("$.hasLlmKey").value(true));

        // add a Gemini key with an explicit model override.
        mvc.perform(authed(post("/me/llm-keys").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of(
                                "name", "gem", "key", "AIzaSyAbc1234567890", "model", "gemini-3.5-flash"))),
                token))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.provider").value("gemini"))
                .andExpect(jsonPath("$.model").value("gemini-3.5-flash"));

        mvc.perform(authed(get("/me/llm-keys"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].maskedKey").exists())
                .andExpect(jsonPath("$[0].key").doesNotExist());

        // duplicate name → 409; unknown prefix → 409; blank name → 400.
        mvc.perform(authed(post("/me/llm-keys").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("name", "gem", "key", "sk-ant-x"))), token))
                .andExpect(status().isConflict());
        mvc.perform(authed(post("/me/llm-keys").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("name", "bogus", "key", "nonsense"))), token))
                .andExpect(status().isConflict());
        mvc.perform(authed(post("/me/llm-keys").contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("name", "", "key", "sk-ant-x"))), token))
                .andExpect(status().isBadRequest());

        // deactivate the Anthropic key; the Gemini one is still active, so /me stays true.
        mvc.perform(authed(patch("/me/llm-keys/" + claudeId).contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("isActive", false))), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.isActive").value(false));
        mvc.perform(authed(get("/me"), token)).andExpect(jsonPath("$.hasLlmKey").value(true));

        // delete the Anthropic key → list has only the Gemini one left.
        mvc.perform(authed(delete("/me/llm-keys/" + claudeId), token)).andExpect(status().isNoContent());
        mvc.perform(authed(get("/me/llm-keys"), token)).andExpect(jsonPath("$.length()").value(1));

        // deleting an unknown id → 404.
        mvc.perform(authed(delete("/me/llm-keys/" + java.util.UUID.randomUUID()), token))
                .andExpect(status().isNotFound());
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
