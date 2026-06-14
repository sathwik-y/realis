package dev.vic.credential.dto;

import jakarta.validation.constraints.NotBlank;

/** The raw sandbox secret (API key, token, or JSON blob). Encrypted on receipt; never returned. */
public record StoreCredentialRequest(@NotBlank String value) {}
