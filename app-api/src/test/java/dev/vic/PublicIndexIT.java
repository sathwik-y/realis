package dev.vic;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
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
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

/** The public index served unauthenticated: recency + filters, semantic search (engine vector)
 *  with keyword fallback, get, vendor stats, leaderboard, rate-limited upvotes, and RSS. */
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class PublicIndexIT {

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
    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    EngineClient engine;

    @BeforeEach
    void clean() {
        jdbc.execute("TRUNCATE users, vendors, runs, endpoints, findings, public_findings CASCADE");
    }

    @Test
    void listRecencyAndFilters() throws Exception {
        seedPublic("Acme", "MAJOR", "id is integer", "id is string");
        seedPublic("Acme", "CRITICAL", "endpoint exists", "endpoint 404s");
        seedPublic("Globex", "MINOR", "field present", "field missing");

        mvc.perform(get("/public/findings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(3));
        mvc.perform(get("/public/findings").param("vendor", "Acme"))
                .andExpect(jsonPath("$.length()").value(2));
        mvc.perform(get("/public/findings").param("severity", "CRITICAL"))
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].vendorName").value("Acme"));
    }

    @Test
    void getByIdAndMissing() throws Exception {
        UUID id = seedPublic("Acme", "MAJOR", "claim", "reality").getId();
        mvc.perform(get("/public/findings/" + id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(id.toString()));
        mvc.perform(get("/public/findings/" + UUID.randomUUID()))
                .andExpect(status().isNotFound());
    }

    @Test
    void vendorsAndLeaderboard() throws Exception {
        seedPublic("Acme", "MAJOR", "a", "b");
        seedPublic("Acme", "MINOR", "c", "d");
        seedPublic("Globex", "MAJOR", "e", "f");

        mvc.perform(get("/public/vendors"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2));
        mvc.perform(get("/public/leaderboard"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].vendorName").value("Acme"))
                .andExpect(jsonPath("$[0].findingCount").value(2));
    }

    @Test
    void upvoteIncrementsThenRateLimits() throws Exception {
        UUID id = seedPublic("Acme", "MAJOR", "claim", "reality").getId();
        for (int i = 1; i <= 5; i++) {
            mvc.perform(post("/public/findings/" + id + "/upvote"))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.upvotes").value(i));
        }
        mvc.perform(post("/public/findings/" + id + "/upvote"))
                .andExpect(status().isTooManyRequests());
    }

    @Test
    void rssFeedForVendor() throws Exception {
        seedPublic("Acme", "MAJOR", "id is integer", "id is string");
        mvc.perform(get("/public/vendors/Acme/rss"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith("application/rss+xml"))
                .andExpect(content().string(org.hamcrest.Matchers.containsString("<rss")))
                .andExpect(content().string(org.hamcrest.Matchers.containsString("GET /users")));
    }

    @Test
    void semanticSearchUsesEngineQueryVector() throws Exception {
        PublicFinding target = seedPublic("Acme", "MAJOR", "pagination is documented", "no paging");
        float[] vec = constantVector();
        setEmbedding(target.getId(), vec);
        when(engine.embed(any())).thenReturn(vec);

        mvc.perform(get("/public/findings").param("q", "how does paging work"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].id").value(target.getId().toString()));
    }

    @Test
    void keywordFallbackWhenEngineUnavailable() throws Exception {
        seedPublic("Acme", "MAJOR", "rate limit is 100 rpm", "actual limit is 10 rpm");
        seedPublic("Acme", "MINOR", "totally unrelated", "nothing matches");
        when(engine.embed(any())).thenReturn(null); // engine down -> keyword fallback

        mvc.perform(get("/public/findings").param("q", "rate limit"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].redactedClaimDocs").value("rate limit is 100 rpm"));
    }

    // --- seeding ---

    private PublicFinding seedPublic(String vendorName, String severity, String claim, String obs) {
        User u = users.save(new User(UUID.randomUUID() + "@e.com", "x"));
        Vendor v = new Vendor();
        v.setUserId(u.getId());
        v.setName(vendorName);
        v.setDocsUrl("https://docs");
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
        f.setSeverity(severity);
        f.setClaimInDocs(claim);
        f.setObservedReality(obs);
        findings.save(f);

        PublicFinding pf = new PublicFinding();
        pf.setSourceFindingId(f.getId());
        pf.setVendorName(vendorName);
        pf.setEndpointMethod("GET");
        pf.setEndpointPath("/users");
        pf.setSeverity(severity);
        pf.setRedactedClaimDocs(claim);
        pf.setRedactedObservedReality(obs);
        pf.setReproductionSteps("call GET /users");
        return publics.save(pf);
    }

    private void setEmbedding(UUID id, float[] vec) {
        jdbc.update("UPDATE public_findings SET embedding = CAST(? AS vector) WHERE id = ?",
                vectorLiteral(vec), id);
    }

    private static String vectorLiteral(float[] v) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < v.length; i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(v[i]);
        }
        return sb.append(']').toString();
    }

    private static float[] constantVector() {
        float[] v = new float[1536];
        java.util.Arrays.fill(v, 0.001f);
        return v;
    }
}
