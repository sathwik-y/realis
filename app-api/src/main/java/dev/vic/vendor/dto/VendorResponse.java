package dev.vic.vendor.dto;

import dev.vic.vendor.Vendor;
import java.time.OffsetDateTime;
import java.util.UUID;

public record VendorResponse(
        UUID id,
        String name,
        String docsUrl,
        String sandboxBaseUrl,
        String prodBaseUrl,
        String authType,
        String scheduleCron,
        UUID lastRunId,
        OffsetDateTime createdAt) {

    public static VendorResponse from(Vendor v) {
        return new VendorResponse(
                v.getId(), v.getName(), v.getDocsUrl(), v.getSandboxBaseUrl(), v.getProdBaseUrl(),
                v.getAuthType(), v.getScheduleCron(), v.getLastRunId(), v.getCreatedAt());
    }
}
