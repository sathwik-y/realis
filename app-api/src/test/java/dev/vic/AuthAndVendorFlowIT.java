package dev.vic;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import dev.vic.endpointcat.Endpoint;
import dev.vic.endpointcat.EndpointRepository;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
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

/** Full stack against a real Postgres (Flyway-migrated), driven through the security filter
 *  chain via MockMvc: auth, row scoping, credentials, API tokens, endpoint policy. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class AuthAndVendorFlowIT {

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

    @Autowired
    EndpointRepository endpointRepo;

    @Test
    void signupLoginMeAndErrors() throws Exception {
        String token = signup("a@example.com");

        mvc.perform(authed(get("/me"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("a@example.com"));

        mvc.perform(get("/me")).andExpect(status().isUnauthorized());

        mvc.perform(jsonPost("/auth/signup", Map.of("email", "a@example.com", "password", "password123")))
                .andExpect(status().isConflict());

        mvc.perform(jsonPost("/auth/login", Map.of("email", "a@example.com", "password", "wrongwrong")))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void vendorCrudIsRowScoped() throws Exception {
        String alice = signup("alice@example.com");
        String bob = signup("bob@example.com");

        String vendorId = readId(mvc.perform(authed(
                        jsonPost("/vendors", Map.of("name", "Stripe", "docsUrl",
                                "https://stripe.com/docs", "authType", "BEARER")), alice))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString());

        mvc.perform(authed(get("/vendors"), alice))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1));

        mvc.perform(authed(get("/vendors/" + vendorId), bob)).andExpect(status().isNotFound());
        mvc.perform(authed(get("/vendors"), bob))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void credentialStoredAndApiTokenAuthenticates() throws Exception {
        String token = signup("c@example.com");
        String vendorId = readId(mvc.perform(authed(
                        jsonPost("/vendors", Map.of("name", "V", "docsUrl", "https://x")), token))
                .andReturn().getResponse().getContentAsString());

        mvc.perform(authed(jsonPost("/vendors/" + vendorId + "/credentials",
                        Map.of("value", "sk_test_123")), token))
                .andExpect(status().isNoContent());

        String apiToken = readField(mvc.perform(authed(
                        jsonPost("/auth/tokens", Map.of("name", "script")), token))
                .andReturn().getResponse().getContentAsString(), "token");
        assertThat(apiToken).startsWith("vic_");

        mvc.perform(authed(get("/me"), apiToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("c@example.com"));
    }

    @Test
    void endpointPolicyPatch() throws Exception {
        String token = signup("e@example.com");
        String vendorId = readId(mvc.perform(authed(
                        jsonPost("/vendors", Map.of("name", "V", "docsUrl", "https://x")), token))
                .andReturn().getResponse().getContentAsString());

        Endpoint ep = new Endpoint();
        ep.setVendorId(UUID.fromString(vendorId));
        ep.setMethod("GET");
        ep.setPath("/things");
        ep.setUniqueKey(vendorId + "|GET|/things");
        endpointRepo.save(ep);

        mvc.perform(authed(get("/vendors/" + vendorId + "/endpoints"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1));

        mvc.perform(authed(patch("/vendors/" + vendorId + "/endpoints/" + ep.getId())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("userPolicy", "SKIP"))), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userPolicy").value("SKIP"));
    }

    // --- helpers ---

    private String signup(String email) throws Exception {
        String body = mvc.perform(jsonPost("/auth/signup",
                        Map.of("email", email, "password", "password123")))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return readField(body, "accessToken");
    }

    private MockHttpServletRequestBuilder jsonPost(String path, Object body) {
        return post(path).contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(body));
    }

    private MockHttpServletRequestBuilder authed(MockHttpServletRequestBuilder b, String token) {
        return b.header("Authorization", "Bearer " + token);
    }

    @SuppressWarnings("unchecked")
    private String readField(String jsonBody, String field) {
        return (String) json.readValue(jsonBody, Map.class).get(field);
    }

    private String readId(String jsonBody) {
        return readField(jsonBody, "id");
    }
}
