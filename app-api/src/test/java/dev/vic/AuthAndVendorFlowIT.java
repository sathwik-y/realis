package dev.vic;

import static org.assertj.core.api.Assertions.assertThat;

import dev.vic.endpointcat.Endpoint;
import dev.vic.endpointcat.EndpointRepository;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

/** Full HTTP flow against a real Postgres (Flyway-migrated): auth, row scoping, credentials,
 *  API tokens, endpoint policy. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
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
    TestRestTemplate rest;

    @Autowired
    EndpointRepository endpointRepo;

    @Test
    void signupLoginMeAndErrors() {
        String token = signup("a@example.com");

        ResponseEntity<Map> me = get("/me", token);
        assertThat(me.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(me.getBody().get("email")).isEqualTo("a@example.com");

        assertThat(rest.getForEntity("/me", Map.class).getStatusCode())
                .isEqualTo(HttpStatus.UNAUTHORIZED);

        ResponseEntity<Map> dup = rest.postForEntity("/auth/signup",
                Map.of("email", "a@example.com", "password", "password123"), Map.class);
        assertThat(dup.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);

        ResponseEntity<Map> badLogin = rest.postForEntity("/auth/login",
                Map.of("email", "a@example.com", "password", "wrongwrong"), Map.class);
        assertThat(badLogin.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    }

    @Test
    void vendorCrudIsRowScoped() {
        String alice = signup("alice@example.com");
        String bob = signup("bob@example.com");

        String vendorId = (String) post("/vendors",
                Map.of("name", "Stripe", "docsUrl", "https://stripe.com/docs", "authType", "BEARER"),
                alice, HttpStatus.CREATED).getBody().get("id");

        assertThat(getList("/vendors", alice)).hasSize(1);

        ResponseEntity<Map> bobGet = get("/vendors/" + vendorId, bob);
        assertThat(bobGet.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        assertThat(getList("/vendors", bob)).isEmpty();
    }

    @Test
    void credentialStoredAndApiTokenAuthenticates() {
        String token = signup("c@example.com");
        String vendorId = (String) post("/vendors",
                Map.of("name", "V", "docsUrl", "https://x"), token, HttpStatus.CREATED)
                .getBody().get("id");

        ResponseEntity<Void> stored = rest.exchange("/vendors/" + vendorId + "/credentials",
                HttpMethod.POST, new HttpEntity<>(Map.of("value", "sk_test_123"), bearer(token)),
                Void.class);
        assertThat(stored.getStatusCode()).isEqualTo(HttpStatus.NO_CONTENT);

        ResponseEntity<Map> tok = post("/auth/tokens", Map.of("name", "script"), token, HttpStatus.OK);
        String apiToken = (String) tok.getBody().get("token");
        assertThat(apiToken).startsWith("vic_");

        ResponseEntity<Map> me = get("/me", apiToken);
        assertThat(me.getBody().get("email")).isEqualTo("c@example.com");
    }

    @Test
    void endpointPolicyPatch() {
        String token = signup("e@example.com");
        String vendorId = (String) post("/vendors",
                Map.of("name", "V", "docsUrl", "https://x"), token, HttpStatus.CREATED)
                .getBody().get("id");

        Endpoint ep = new Endpoint();
        ep.setVendorId(UUID.fromString(vendorId));
        ep.setMethod("GET");
        ep.setPath("/things");
        ep.setUniqueKey(vendorId + "|GET|/things");
        endpointRepo.save(ep);

        assertThat(getList("/vendors/" + vendorId + "/endpoints", token)).hasSize(1);

        ResponseEntity<Map> patched = rest.exchange(
                "/vendors/" + vendorId + "/endpoints/" + ep.getId(), HttpMethod.PATCH,
                new HttpEntity<>(Map.of("userPolicy", "SKIP"), bearer(token)), Map.class);
        assertThat(patched.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(patched.getBody().get("userPolicy")).isEqualTo("SKIP");
    }

    // --- helpers ---

    private String signup(String email) {
        ResponseEntity<Map> r = rest.postForEntity("/auth/signup",
                Map.of("email", email, "password", "password123"), Map.class);
        assertThat(r.getStatusCode()).isEqualTo(HttpStatus.OK);
        return (String) r.getBody().get("accessToken");
    }

    private HttpHeaders bearer(String token) {
        HttpHeaders h = new HttpHeaders();
        h.setBearerAuth(token);
        h.setContentType(MediaType.APPLICATION_JSON);
        return h;
    }

    private ResponseEntity<Map> get(String path, String token) {
        return rest.exchange(path, HttpMethod.GET, new HttpEntity<>(bearer(token)), Map.class);
    }

    private List<?> getList(String path, String token) {
        return rest.exchange(path, HttpMethod.GET, new HttpEntity<>(bearer(token)), List.class).getBody();
    }

    private ResponseEntity<Map> post(String path, Object body, String token, HttpStatus expected) {
        ResponseEntity<Map> r = rest.exchange(path, HttpMethod.POST,
                new HttpEntity<>(body, bearer(token)), Map.class);
        assertThat(r.getStatusCode()).isEqualTo(expected);
        return r;
    }
}
