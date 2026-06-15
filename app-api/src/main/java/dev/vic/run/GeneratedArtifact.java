package dev.vic.run;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.OffsetDateTime;
import java.util.UUID;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UuidGenerator;

/** A code/spec/bundle artifact produced by a run and stored in the blob store. Engine-written. */
@Entity
@Table(name = "generated_artifacts")
@Getter
@Setter
@NoArgsConstructor
public class GeneratedArtifact {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "run_id", nullable = false)
    private UUID runId;

    @Column(name = "artifact_type")
    private String artifactType;

    @Column(name = "s3_key", nullable = false)
    private String s3Key;

    @Column(name = "version_tag")
    private String versionTag;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;
}
