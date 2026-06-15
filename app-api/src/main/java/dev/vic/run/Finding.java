package dev.vic.run;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.OffsetDateTime;
import java.util.Map;
import java.util.UUID;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UuidGenerator;
import org.hibernate.type.SqlTypes;

/**
 * A docs-vs-reality finding. Written by the engine; the user reads it and changes its lifecycle
 * (dispute/dismiss/promote-to-public), so user_status and public_finding_id are writable here.
 */
@Entity
@Table(name = "findings")
@Getter
@Setter
@NoArgsConstructor
public class Finding {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "run_id", nullable = false)
    private UUID runId;

    @Column(name = "endpoint_id", nullable = false)
    private UUID endpointId;

    private String severity;

    @Column(name = "claim_in_docs")
    private String claimInDocs;

    @Column(name = "observed_reality")
    private String observedReality;

    @Column(name = "suggested_correction")
    private String suggestedCorrection;

    @Column(name = "llm_explanation")
    private String llmExplanation;

    @Column(name = "user_status", nullable = false)
    private String userStatus = "OPEN";

    @Column(name = "public_finding_id")
    private UUID publicFindingId;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "adversarial_votes")
    private Map<String, Object> adversarialVotes;

    @Column(nullable = false)
    private boolean confirmed = false;

    @Column(name = "attestation_s3_key")
    private String attestationS3Key;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;
}
