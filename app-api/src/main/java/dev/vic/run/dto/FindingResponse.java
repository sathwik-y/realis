package dev.vic.run.dto;

import dev.vic.run.Finding;
import java.time.OffsetDateTime;
import java.util.UUID;

public record FindingResponse(
        UUID id,
        UUID endpointId,
        String severity,
        String claimInDocs,
        String observedReality,
        String suggestedCorrection,
        String llmExplanation,
        String userStatus,
        boolean confirmed,
        UUID publicFindingId,
        OffsetDateTime createdAt) {

    public static FindingResponse from(Finding f) {
        return new FindingResponse(
                f.getId(), f.getEndpointId(), f.getSeverity(), f.getClaimInDocs(),
                f.getObservedReality(), f.getSuggestedCorrection(), f.getLlmExplanation(),
                f.getUserStatus(), f.isConfirmed(), f.getPublicFindingId(), f.getCreatedAt());
    }
}
