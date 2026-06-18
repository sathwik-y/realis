package dev.vic.engine;

import java.net.http.HttpClient;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import tools.jackson.databind.ObjectMapper;

/**
 * Thin HTTP client to the Python engine for the few cross-plane needs the control plane can't do
 * itself: embedding a search query (Java never calls an LLM), verifying an attestation bundle (one
 * canonical verifier), and presigning blob downloads. Both directions go through the shared
 * ObjectMapper as String bodies (a bare RestClient.builder() carries no JSON message converter),
 * and the client is pinned to HTTP/1.1 — the JDK HttpClient defaults to HTTP/2, whose upgrade
 * handshake against the engine's uvicorn (HTTP/1.1) drops the POST body, so every POST 422s.
 */
@Component
public class EngineClient {

    private static final Logger log = LoggerFactory.getLogger(EngineClient.class);

    private final RestClient http;
    private final ObjectMapper mapper;

    public EngineClient(
            ObjectMapper mapper,
            @Value("${vic.engine.base-url:http://localhost:8000}") String baseUrl) {
        this.mapper = mapper;
        HttpClient jdk = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build();
        this.http = RestClient.builder()
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .baseUrl(baseUrl)
                .build();
    }

    private <T> T post(String uri, Object body, Class<T> type) {
        String response = http.post().uri(uri)
                .contentType(MediaType.APPLICATION_JSON)
                .body(mapper.writeValueAsString(body))
                .retrieve().body(String.class);
        return response == null ? null : mapper.readValue(response, type);
    }

    /** Embed a query string, or null if the engine is unavailable (caller falls back to text). */
    public float[] embed(String text) {
        try {
            EmbedResponse r = post("/internal/embed", Map.of("text", text), EmbedResponse.class);
            if (r == null || r.embedding() == null) {
                return null;
            }
            float[] out = new float[r.embedding().size()];
            for (int i = 0; i < out.length; i++) {
                out[i] = r.embedding().get(i);
            }
            return out;
        } catch (RuntimeException e) {
            log.warn("engine embed failed: {}", e.toString());
            return null;
        }
    }

    /** Verify an attestation bundle (file name -> text content) via the engine. */
    public boolean verifyAttestation(Map<String, String> files) {
        VerifyResponse r = post("/internal/verify-attestation", files, VerifyResponse.class);
        return r != null && r.valid();
    }

    /** Presign a blob GET; returns a direct download URL, or null if the engine is unavailable. */
    public String presign(String key) {
        try {
            PresignResponse r = post("/internal/presign", Map.of("key", key), PresignResponse.class);
            return r == null ? null : r.url();
        } catch (RuntimeException e) {
            log.warn("engine presign failed for key {}: {}", key, e.toString());
            return null;
        }
    }

    record EmbedResponse(List<Float> embedding) {}

    record VerifyResponse(boolean valid) {}

    record PresignResponse(String url) {}
}
