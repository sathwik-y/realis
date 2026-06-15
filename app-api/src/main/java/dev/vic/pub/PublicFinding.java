package dev.vic.pub;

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

/**
 * A finding promoted to the public index. The engine writes it (redacted, screened, embedded,
 * attested); the control plane reads it and serves the public API. The pgvector {@code embedding}
 * column is intentionally not mapped here — semantic search runs through native queries.
 */
@Entity
@Table(name = "public_findings")
@Getter
@Setter
@NoArgsConstructor
public class PublicFinding {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "source_finding_id", nullable = false)
    private UUID sourceFindingId;

    @Column(name = "vendor_name", nullable = false)
    private String vendorName;

    @Column(name = "endpoint_method", nullable = false)
    private String endpointMethod;

    @Column(name = "endpoint_path", nullable = false)
    private String endpointPath;

    private String severity;

    @Column(name = "redacted_claim_docs")
    private String redactedClaimDocs;

    @Column(name = "redacted_observed_reality")
    private String redactedObservedReality;

    @Column(name = "reproduction_steps")
    private String reproductionSteps;

    @Column(nullable = false)
    private int upvotes = 0;

    @Column(name = "dispute_count", nullable = false)
    private int disputeCount = 0;

    @Column(name = "is_takedown", nullable = false)
    private boolean takedown = false;

    @Column(name = "attestation_s3_key")
    private String attestationS3Key;

    @Column(name = "attestation_signature")
    private String attestationSignature;

    @Column(name = "attestation_pubkey")
    private String attestationPubkey;

    @CreationTimestamp
    @Column(name = "published_at", updatable = false)
    private OffsetDateTime publishedAt;
}
