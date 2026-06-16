package dev.vic.user.dto;

import dev.vic.user.UserLlmKey;
import java.time.OffsetDateTime;
import java.util.UUID;

/** A key as returned to the client — masked preview only, never the raw key. */
public record LlmKeyResponse(
        UUID id,
        String name,
        String provider,
        String model,
        String maskedKey,
        boolean isActive,
        OffsetDateTime createdAt) {

    public static LlmKeyResponse from(UserLlmKey k) {
        return new LlmKeyResponse(
                k.getId(), k.getName(), k.getProvider(), k.getModel(),
                k.getKeyPreview(), k.isActive(), k.getCreatedAt());
    }
}
