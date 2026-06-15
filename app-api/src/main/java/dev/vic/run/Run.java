package dev.vic.run;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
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
 * A verification run. The control plane creates it (PENDING_CONFIRM) and confirms it (enqueues the
 * pipeline job); the Python engine then owns the status/cost/progress transitions, which the
 * dashboard reads back here and streams over SSE.
 */
@Entity
@Table(name = "runs")
@Getter
@Setter
@NoArgsConstructor
public class Run {

    @Id
    @UuidGenerator
    private UUID id;

    @Column(name = "vendor_id", nullable = false)
    private UUID vendorId;

    @Column(nullable = false)
    private String status = "PENDING_CONFIRM";

    @Column(nullable = false)
    private String trigger = "MANUAL";

    @Column(name = "cost_estimate_usd")
    private BigDecimal costEstimateUsd;

    @Column(name = "cost_actual_usd", nullable = false)
    private BigDecimal costActualUsd = BigDecimal.ZERO;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "cost_breakdown")
    private Map<String, Object> costBreakdown;

    @Column(name = "max_usd")
    private BigDecimal maxUsd;

    @Column(name = "max_probes")
    private Integer maxProbes;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "progress")
    private Map<String, Object> progress;

    @Column
    private String error;

    @Column(name = "started_at")
    private OffsetDateTime startedAt;

    @Column(name = "completed_at")
    private OffsetDateTime completedAt;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private OffsetDateTime createdAt;
}
