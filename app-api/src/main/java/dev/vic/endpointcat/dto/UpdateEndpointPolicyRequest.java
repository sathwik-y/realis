package dev.vic.endpointcat.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record UpdateEndpointPolicyRequest(
        @NotBlank
        @Pattern(regexp = "READ_ONLY|READ_WRITE_WITH_CLEANUP|SKIP",
                message = "must be one of READ_ONLY, READ_WRITE_WITH_CLEANUP, SKIP")
        String userPolicy) {}
