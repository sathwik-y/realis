package dev.vic.engine;

import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Thin HTTP client to the Python engine for the few cross-plane needs the control plane can't do
 * itself: embedding a search query (Java never calls an LLM) and verifying an attestation bundle
 * (one canonical verifier, no crypto re-implementation). Both degrade gracefully if the engine is
 * unreachable, so the rest of the API keeps working.
 */
@Component
public class EngineClient {

    private final RestClient http;

    public EngineClient(@Value("${vic.engine.base-url:http://localhost:8000}") String baseUrl) {
        this.http = RestClient.builder().baseUrl(baseUrl).build();
    }

    /** Embed a query string, or null if the engine is unavailable (caller falls back to text). */
    public float[] embed(String text) {
        try {
            EmbedResponse r = http.post().uri("/internal/embed")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of("text", text))
                    .retrieve().body(EmbedResponse.class);
            if (r == null || r.embedding() == null) {
                return null;
            }
            float[] out = new float[r.embedding().size()];
            for (int i = 0; i < out.length; i++) {
                out[i] = r.embedding().get(i);
            }
            return out;
        } catch (RuntimeException e) {
            return null;
        }
    }

    /** Verify an attestation bundle (file name -> text content) via the engine. */
    public boolean verifyAttestation(Map<String, String> files) {
        VerifyResponse r = http.post().uri("/internal/verify-attestation")
                .contentType(MediaType.APPLICATION_JSON)
                .body(files)
                .retrieve().body(VerifyResponse.class);
        return r != null && r.valid();
    }

    /** Presign a blob GET; returns a direct download URL, or null if the engine is unavailable. */
    public String presign(String key) {
        try {
            PresignResponse r = http.post().uri("/internal/presign")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of("key", key))
                    .retrieve().body(PresignResponse.class);
            return r == null ? null : r.url();
        } catch (RuntimeException e) {
            return null;
        }
    }

    record EmbedResponse(List<Float> embedding) {}

    record VerifyResponse(boolean valid) {}

    record PresignResponse(String url) {}
}
