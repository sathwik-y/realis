package dev.vic.run.dto;

import dev.vic.run.Run;
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.Map;
import java.util.UUID;

public record RunResponse(
        UUID id,
        UUID vendorId,
        String status,
        String trigger,
        BigDecimal costEstimateUsd,
        BigDecimal costActualUsd,
        Map<String, Object> costBreakdown,
        BigDecimal maxUsd,
        Integer maxProbes,
        Map<String, Object> progress,
        String error,
        OffsetDateTime startedAt,
        OffsetDateTime completedAt,
        OffsetDateTime createdAt) {

    public static RunResponse from(Run r) {
        return new RunResponse(
                r.getId(), r.getVendorId(), r.getStatus(), r.getTrigger(),
                r.getCostEstimateUsd(), r.getCostActualUsd(), r.getCostBreakdown(),
                r.getMaxUsd(), r.getMaxProbes(), r.getProgress(), r.getError(),
                r.getStartedAt(), r.getCompletedAt(), r.getCreatedAt());
    }
}
