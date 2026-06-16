package dev.vic.user;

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

/** One bring-your-own LLM key. The set of a user's {@code active} keys is the engine's rotation
 *  pool. The key value is stored envelope-encrypted (AAD = user id) and never returned — only a
 *  non-secret masked preview. */
@Entity
@Table(name = "user_llm_keys")
@Getter
@Setter
@NoArgsConstructor
public class UserLlmKey {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "user_id", nullable = false)
    private UUID userId;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String provider; // anthropic | openai | gemini

    @Column(nullable = false)
    private String model;

    @Column(name = "key_encrypted", nullable = false)
    private byte[] keyEncrypted;

    @Column(name = "key_preview", nullable = false)
    private String keyPreview;

    @Column(name = "is_active", nullable = false)
    private boolean active = true;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;

    @Column(name = "last_used_at")
    private OffsetDateTime lastUsedAt;
}
