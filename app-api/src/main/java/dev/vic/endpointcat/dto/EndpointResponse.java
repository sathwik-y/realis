package dev.vic.endpointcat.dto;

import dev.vic.endpointcat.Endpoint;
import java.time.OffsetDateTime;
import java.util.UUID;

public record EndpointResponse(
        UUID id,
        String method,
        String path,
        String safetyClass,
        String userPolicy,
        Double verifiedConfidence,
        String status,
        OffsetDateTime lastVerifiedAt) {

    public static EndpointResponse from(Endpoint e) {
        return new EndpointResponse(
                e.getId(), e.getMethod(), e.getPath(), e.getSafetyClass(), e.getUserPolicy(),
                e.getVerifiedConfidence(), e.getStatus(), e.getLastVerifiedAt());
    }
}
