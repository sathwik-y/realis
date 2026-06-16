package dev.vic.user.dto;

/** Partial update — any field left null is unchanged. The raw key itself cannot be edited. */
public record UpdateLlmKeyRequest(Boolean isActive, String model, String name) {}
