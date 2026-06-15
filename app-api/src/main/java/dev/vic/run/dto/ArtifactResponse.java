package dev.vic.run.dto;

import dev.vic.run.GeneratedArtifact;
import java.time.OffsetDateTime;
import java.util.UUID;

public record ArtifactResponse(
        UUID id,
        String artifactType,
        String s3Key,
        String versionTag,
        OffsetDateTime createdAt) {

    public static ArtifactResponse from(GeneratedArtifact a) {
        return new ArtifactResponse(
                a.getId(), a.getArtifactType(), a.getS3Key(), a.getVersionTag(), a.getCreatedAt());
    }
}
