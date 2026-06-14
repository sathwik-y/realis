package dev.vic.endpointcat;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.OffsetDateTime;
import java.util.UUID;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.UuidGenerator;

/** A discovered API endpoint. Populated by the engine; the user can read it and set its policy. */
@Entity
@Table(name = "endpoints")
@Getter
@Setter
@NoArgsConstructor
public class Endpoint {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "vendor_id", nullable = false)
    private UUID vendorId;

    @Column(nullable = false)
    private String method;

    @Column(nullable = false)
    private String path;

    @Column(name = "unique_key", nullable = false)
    private String uniqueKey;

    @Column(name = "safety_class")
    private String safetyClass;

    @Column(name = "user_policy", nullable = false)
    private String userPolicy = "READ_ONLY";

    @Column(name = "verified_confidence")
    private Double verifiedConfidence;

    private String status;

    @Column(name = "last_verified_at")
    private OffsetDateTime lastVerifiedAt;
}
