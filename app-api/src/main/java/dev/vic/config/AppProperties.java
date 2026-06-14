package dev.vic.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/** All {@code vic.*} settings, bound from application.yml / environment. */
@ConfigurationProperties(prefix = "vic")
public record AppProperties(
        String appName,
        String jwtSecret,
        String masterKey,
        S3 s3,
        Queue queue) {

    public record S3(String endpoint, String accessKey, String secretKey, String bucket) {}

    public record Queue(String stream) {}
}
