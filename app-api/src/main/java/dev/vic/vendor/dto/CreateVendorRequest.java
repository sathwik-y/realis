package dev.vic.vendor.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record CreateVendorRequest(
        @NotBlank String name,
        @NotBlank String docsUrl,
        String sandboxBaseUrl,
        String prodBaseUrl,
        @Pattern(regexp = "OAUTH2|API_KEY|BEARER|BASIC|UNKNOWN",
                message = "must be one of OAUTH2, API_KEY, BEARER, BASIC, UNKNOWN")
        String authType) {}
