package dev.vic.credential;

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

@Entity
@Table(name = "sandbox_credentials")
@Getter
@Setter
@NoArgsConstructor
public class SandboxCredential {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "vendor_id", nullable = false)
    private UUID vendorId;

    @Column(name = "encrypted_payload", nullable = false)
    private byte[] encryptedPayload;

    @Column(name = "kms_key_id")
    private String kmsKeyId;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;

    @Column(name = "last_used_at")
    private OffsetDateTime lastUsedAt;

    public SandboxCredential(UUID vendorId, byte[] encryptedPayload, String kmsKeyId) {
        this.vendorId = vendorId;
        this.encryptedPayload = encryptedPayload;
        this.kmsKeyId = kmsKeyId;
    }
}
