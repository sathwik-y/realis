package dev.vic.pub.dto;

import dev.vic.pub.PublicFinding;
import java.time.OffsetDateTime;
import java.util.UUID;

public record PublicFindingResponse(
        UUID id,
        String vendorName,
        String endpointMethod,
        String endpointPath,
        String severity,
        String redactedClaimDocs,
        String redactedObservedReality,
        String reproductionSteps,
        int upvotes,
        int disputeCount,
        boolean hasAttestation,
        OffsetDateTime publishedAt) {

    public static PublicFindingResponse from(PublicFinding f) {
        return new PublicFindingResponse(
                f.getId(), f.getVendorName(), f.getEndpointMethod(), f.getEndpointPath(),
                f.getSeverity(), f.getRedactedClaimDocs(), f.getRedactedObservedReality(),
                f.getReproductionSteps(), f.getUpvotes(), f.getDisputeCount(),
                f.getAttestationSignature() != null, f.getPublishedAt());
    }
}
