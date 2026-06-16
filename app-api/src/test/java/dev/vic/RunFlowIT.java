package dev.vic;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import dev.vic.endpointcat.Endpoint;
import dev.vic.endpointcat.EndpointRepository;
import dev.vic.engine.EngineClient;
import dev.vic.queue.JobQueue;
import dev.vic.run.Finding;
import dev.vic.run.FindingRepository;
import dev.vic.run.GeneratedArtifact;
import dev.vic.run.GeneratedArtifactRepository;
import dev.vic.run.Run;
import dev.vic.run.RunRepository;
import java.math.BigDecimal;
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
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.ObjectMapper;

/** The run lifecycle through the security filter chain against a real Postgres: create (estimate)
 *  → confirm (enqueues RUN_PIPELINE) → status → cancel, plus findings/artifacts listing, row
 *  scoping, and SSE. The engine job queue is stubbed so we can assert what gets enqueued. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class RunFlowIT {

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
    RunRepository runRepo;

    @Autowired
    EndpointRepository endpointRepo;

    @Autowired
    FindingRepository findingRepo;

    @Autowired
    GeneratedArtifactRepository artifactRepo;

    @MockitoBean
    JobQueue jobQueue;

    @MockitoBean
    EngineClient engine;

    @Test
    void createConfirmStatusCancel() throws Exception {
        String token = signup("run-a@example.com");
        String vendorId = createVendor(token);

        // create → 201 PENDING_CONFIRM with a cost estimate
        String runId = readId(mvc.perform(authed(jsonPost(
                        "/vendors/" + vendorId + "/runs", Map.of("maxUsd", 2.5, "maxProbes", 40)), token))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.status").value("PENDING_CONFIRM"))
                .andExpect(jsonPath("$.costEstimateUsd").value(2.5))
                .andExpect(jsonPath("$.maxProbes").value(40))
                .andReturn().getResponse().getContentAsString());

        // confirm → CRAWLING and a RUN_PIPELINE job is enqueued with the run id
        mvc.perform(authed(post("/runs/" + runId + "/confirm"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("CRAWLING"));
        verify(jobQueue).publish(eq("RUN_PIPELINE"), any());

        // the vendor now points at this run, so the UI can resume it after navigating away
        mvc.perform(authed(get("/vendors/" + vendorId), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.lastRunId").value(runId));

        // confirming again is a conflict
        mvc.perform(authed(post("/runs/" + runId + "/confirm"), token))
                .andExpect(status().isConflict());

        // status
        mvc.perform(authed(get("/runs/" + runId), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(runId));

        // cancel → CANCELLED
        mvc.perform(authed(post("/runs/" + runId + "/cancel"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("CANCELLED"));
    }

    @Test
    void resumeRestartsAFailedRunFromCheckpoint() throws Exception {
        String token = signup("run-resume@example.com");
        String vendorId = createVendor(token);
        String runId = readId(mvc.perform(authed(jsonPost(
                        "/vendors/" + vendorId + "/runs", Map.of()), token))
                .andReturn().getResponse().getContentAsString());

        // drive it to FAILED, as the engine would on an error
        Run run = runRepo.findById(UUID.fromString(runId)).orElseThrow();
        run.setStatus("FAILED");
        run.setError("api.example.io is not in the allowlist []");
        runRepo.save(run);

        // resume → back to a running state, error cleared, RUN_PIPELINE enqueued with resume=true
        mvc.perform(authed(post("/runs/" + runId + "/resume"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("CRAWLING"));
        verify(jobQueue).publish(eq("RUN_PIPELINE"), argThat(p -> Boolean.TRUE.equals(p.get("resume"))));

        // a run that isn't FAILED can't be resumed
        mvc.perform(authed(post("/runs/" + runId + "/resume"), token))
                .andExpect(status().isConflict());
    }

    @Test
    void findingsAndArtifactsAreListed() throws Exception {
        String token = signup("run-b@example.com");
        String vendorId = createVendor(token);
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
        findingRepo.save(f);

        GeneratedArtifact a = new GeneratedArtifact();
        a.setRunId(UUID.fromString(runId));
        a.setArtifactType("PYTHON_SDK");
        a.setS3Key("artifacts/" + runId + "/");
        a.setVersionTag("0.1.0");
        artifactRepo.save(a);

        mvc.perform(authed(get("/runs/" + runId + "/findings"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].severity").value("MAJOR"))
                .andExpect(jsonPath("$[0].confirmed").value(true));

        mvc.perform(authed(get("/runs/" + runId + "/artifacts"), token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].artifactType").value("PYTHON_SDK"));

        when(engine.presign(eq("artifacts/" + runId + "/")))
                .thenReturn("http://minio.local/vic/artifacts/" + runId + "/?sig=abc");
        mvc.perform(authed(get("/runs/" + runId + "/artifacts/" + a.getId() + "/download"), token))
                .andExpect(status().isFound())
                .andExpect(header().string("Location",
                        "http://minio.local/vic/artifacts/" + runId + "/?sig=abc"));
    }

    @Test
    void runAccessIsRowScoped() throws Exception {
        String alice = signup("run-alice@example.com");
        String bob = signup("run-bob@example.com");
        String vendorId = createVendor(alice);
        String runId = readId(mvc.perform(authed(jsonPost(
                        "/vendors/" + vendorId + "/runs", Map.of()), alice))
                .andReturn().getResponse().getContentAsString());

        mvc.perform(authed(get("/runs/" + runId), bob)).andExpect(status().isNotFound());
        mvc.perform(authed(post("/runs/" + runId + "/confirm"), bob)).andExpect(status().isNotFound());
        mvc.perform(authed(get("/runs/" + UUID.randomUUID()), alice)).andExpect(status().isNotFound());
    }

    @Test
    void sseEmitsCurrentStatusForTerminalRun() throws Exception {
        String token = signup("run-sse@example.com");
        String vendorId = createVendor(token);
        String runId = readId(mvc.perform(authed(jsonPost(
                        "/vendors/" + vendorId + "/runs", Map.of()), token))
                .andReturn().getResponse().getContentAsString());

        Run run = runRepo.findById(UUID.fromString(runId)).orElseThrow();
        run.setStatus("COMPLETED");
        runRepo.save(run);

        MvcResult res = mvc.perform(authed(get("/runs/" + runId + "/events")
                        .accept(MediaType.TEXT_EVENT_STREAM), token))
                .andExpect(request().asyncStarted())
                .andReturn();

        // the poll loop emits the current status immediately, then completes (terminal run)
        String body = mvc.perform(asyncDispatch(res))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(body).contains("COMPLETED");
    }

    // --- helpers ---

    private String signup(String email) throws Exception {
        String body = mvc.perform(jsonPost("/auth/signup",
                        Map.of("email", email, "password", "password123")))
                .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        return readField(body, "accessToken");
    }

    private String createVendor(String token) throws Exception {
        return readId(mvc.perform(authed(jsonPost("/vendors",
                        Map.of("name", "V", "docsUrl", "https://x", "sandboxBaseUrl",
                                "https://api.x.test")), token))
                .andReturn().getResponse().getContentAsString());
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
