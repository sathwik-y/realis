package dev.vic.user.dto;

import jakarta.validation.constraints.NotBlank;

public record StoreLlmKeyRequest(@NotBlank String key) {}
