package dev.vic;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import dev.vic.endpointcat.Endpoint;
import dev.vic.endpointcat.EndpointRepository;
import dev.vic.queue.JobQueue;
import dev.vic.run.Finding;
import dev.vic.run.FindingRepository;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.ObjectMapper;

/** A finding's lifecycle through the API: promote-to-public enqueues PUBLISH_FINDING; dispute and
 *  dismiss change its user status; all of it is row-scoped to the owning user. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class FindingLifecycleIT {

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

    @Autowired
    FindingRepository findingRepo;

    @MockitoBean
    JobQueue jobQueue;

    @Test
    void promoteEnqueuesPublishJob() throws Exception {
        String token = signup("fl-a@example.com");
        UUID findingId = seedFinding(token);

        mvc.perform(authed(post("/findings/" + findingId + "/promote-to-public"), token))
                .andExpect(status().isAccepted());
        verify(jobQueue).publish(eq("PUBLISH_FINDING"), any());
    }

    @Test
    void disputeAndDismissChangeStatus() throws Exception {
        String token = signup("fl-b@example.com");
        UUID findingId = seedFinding(token);

        mvc.perform(authed(post("/findings/" + findingId + "/dispute"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userStatus").value("DISPUTED"));

        mvc.perform(authed(post("/findings/" + findingId + "/dismiss"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userStatus").value("DISMISSED"));
    }

    @Test
    void lifecycleIsRowScoped() throws Exception {
        String alice = signup("fl-alice@example.com");
        String bob = signup("fl-bob@example.com");
        UUID findingId = seedFinding(alice);

        mvc.perform(authed(post("/findings/" + findingId + "/dispute"), bob))
                .andExpect(status().isNotFound());
    }

    /** Create a vendor + run via the API (so ownership is real), then seed an endpoint + finding. */
    private UUID seedFinding(String token) throws Exception {
        String vendorId = readId(mvc.perform(authed(jsonPost("/vendors",
                        Map.of("name", "V", "docsUrl", "https://x")), token))
                .andReturn().getResponse().getContentAsString());
        String runId = readId(mvc.perform(authed(jsonPost(
                        "/vendors/" + vendorId + "/runs", Map.of()), token))
                .andReturn().getResponse().getContentAsString());

        Endpoint ep = new Endpoint();
        ep.setVendorId(UUID.fromString(vendorId));
        ep.setMethod("GET");
        ep.setPath("/users");
        ep.setUniqueKey(vendorId + "|GET|/users");
        endpointRepo.save(ep);

        Finding f = new Finding();
        f.setRunId(UUID.fromString(runId));
        f.setEndpointId(ep.getId());
        f.setSeverity("MAJOR");
        f.setClaimInDocs("id is an integer");
        f.setObservedReality("id is a string");
        f.setConfirmed(true);
        return findingRepo.save(f).getId();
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
        return String.valueOf(json.readValue(jsonBody, Map.class).get(field));
    }

    private String readId(String jsonBody) {
        return readField(jsonBody, "id");
    }
}
