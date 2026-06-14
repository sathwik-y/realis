package dev.vic.vendor;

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
@Table(name = "vendors")
@Getter
@Setter
@NoArgsConstructor
public class Vendor {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "user_id", nullable = false)
    private UUID userId;

    @Column(nullable = false)
    private String name;

    @Column(name = "docs_url", nullable = false)
    private String docsUrl;

    @Column(name = "sandbox_base_url")
    private String sandboxBaseUrl;

    @Column(name = "prod_base_url")
    private String prodBaseUrl;

    @Column(name = "auth_type", nullable = false)
    private String authType = "UNKNOWN";

    @Column(name = "schedule_cron")
    private String scheduleCron;

    @Column(name = "last_run_id")
    private UUID lastRunId;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;
}
