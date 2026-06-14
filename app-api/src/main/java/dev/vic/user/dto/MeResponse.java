package dev.vic.user.dto;

import java.time.OffsetDateTime;
import java.util.UUID;

public record MeResponse(UUID id, String email, String plan, OffsetDateTime createdAt) {}
