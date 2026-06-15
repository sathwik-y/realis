package dev.vic.run.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import java.math.BigDecimal;

/** Optional per-run budget overrides; null falls back to the configured ceiling. */
public record CreateRunRequest(
        @DecimalMin(value = "0.0", inclusive = false) BigDecimal maxUsd,
        @Min(1) Integer maxProbes) {}
