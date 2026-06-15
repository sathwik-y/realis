package dev.vic.config;

import java.math.BigDecimal;
import org.springframework.boot.context.properties.ConfigurationProperties;

/** All {@code vic.*} settings, bound from application.yml / environment. */
@ConfigurationProperties(prefix = "vic")
public record AppProperties(
        String appName,
        String jwtSecret,
        String masterKey,
        S3 s3,
        Queue queue,
        Run run) {

    public record S3(String endpoint, String accessKey, String secretKey, String bucket) {}

    public record Queue(String stream) {}

    /** Default budget ceiling for a manual run; doubles as the up-front cost estimate. */
    public record Run(BigDecimal maxUsd, Integer maxProbes) {}
}
