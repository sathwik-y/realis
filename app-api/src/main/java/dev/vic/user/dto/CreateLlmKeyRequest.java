package dev.vic.user.dto;

import jakarta.validation.constraints.NotBlank;

/** Add a key: a label, the raw key (provider auto-detected), and an optional model override. */
public record CreateLlmKeyRequest(@NotBlank String name, @NotBlank String key, String model) {}
