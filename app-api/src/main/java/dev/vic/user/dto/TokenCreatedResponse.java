package dev.vic.user.dto;

import java.util.UUID;

/** The plaintext token is returned exactly once, here. */
public record TokenCreatedResponse(UUID id, String token) {}
