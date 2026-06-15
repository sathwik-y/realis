package dev.vic;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import dev.vic.endpointcat.Endpoint;
import dev.vic.endpointcat.EndpointRepository;
import dev.vic.engine.EngineClient;
import dev.vic.pub.PublicFinding;
import dev.vic.pub.PublicFindingRepository;
import dev.vic.run.Finding;
import dev.vic.run.FindingRepository;
import dev.vic.run.Run;
import dev.vic.run.RunRepository;
import dev.vic.user.User;
import dev.vic.user.UserRepository;
import dev.vic.vendor.Vendor;
import dev.vic.vendor.VendorRepository;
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
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.ObjectMapper;

/** Attestation download (presigned redirect) and bundle verification (delegated to the engine). */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class AttestationIT {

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
    UserRepository users;
    @Autowired
    VendorRepository vendors;
    @Autowired
    RunRepository runs;
    @Autowired
    EndpointRepository endpoints;
    @Autowired
    FindingRepository findings;
    @Autowired
    PublicFindingRepository publics;

    @MockitoBean
    EngineClient engine;

    @Test
    void downloadRedirectsToPresignedUrl() throws Exception {
        UUID id = seedPublic("attestations/public/x.zip").getId();
        when(engine.presign(eq("attestations/public/x.zip")))
                .thenReturn("http://minio.local/vic/attestations/public/x.zip?sig=abc");

        mvc.perform(get("/public/findings/" + id + "/attestation"))
                .andExpect(status().isFound())
                .andExpect(header().string("Location",
                        "http://minio.local/vic/attestations/public/x.zip?sig=abc"));
    }

    @Test
    void downloadIsNotFoundWithoutAttestation() throws Exception {
        UUID id = seedPublic(null).getId();
        mvc.perform(get("/public/findings/" + id + "/attestation"))
                .andExpect(status().isNotFound());
    }

    @Test
    void verifyDelegatesToEngine() throws Exception {
        when(engine.verifyAttestation(any())).thenReturn(true);
        mvc.perform(post("/public/attestations/verify")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of(
                                "manifest.json", "{}", "signature.txt", "x",
                                "pubkey.txt", "y", "cassette.json", "{}"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.valid").value(true));
    }

    private PublicFinding seedPublic(String attestationKey) {
        User u = users.save(new User(UUID.randomUUID() + "@e.com", "x"));
        Vendor v = new Vendor();
        v.setUserId(u.getId());
        v.setName("Acme");
        v.setDocsUrl("https://d");
        vendors.save(v);
        Run run = new Run();
        run.setVendorId(v.getId());
        run.setStatus("COMPLETED");
        runs.save(run);
        Endpoint ep = new Endpoint();
        ep.setVendorId(v.getId());
        ep.setMethod("GET");
        ep.setPath("/users");
        ep.setUniqueKey(v.getId() + "|GET|/users|" + UUID.randomUUID());
        endpoints.save(ep);
        Finding f = new Finding();
        f.setRunId(run.getId());
        f.setEndpointId(ep.getId());
        f.setSeverity("MAJOR");
        findings.save(f);

        PublicFinding pf = new PublicFinding();
        pf.setSourceFindingId(f.getId());
        pf.setVendorName("Acme");
        pf.setEndpointMethod("GET");
        pf.setEndpointPath("/users");
        pf.setSeverity("MAJOR");
        if (attestationKey != null) {
            pf.setAttestationS3Key(attestationKey);
            pf.setAttestationSignature("sig");
            pf.setAttestationPubkey("pub");
        }
        return publics.save(pf);
    }
}
