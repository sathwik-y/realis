package dev.vic.run;

import dev.vic.config.AppProperties;
import dev.vic.error.ApiExceptions.ConflictException;
import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.queue.JobQueue;
import dev.vic.run.dto.CreateRunRequest;
import dev.vic.vendor.VendorService;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RunService {

    /** Statuses from which a run can no longer transition. */
    static final Set<String> TERMINAL = Set.of("COMPLETED", "FAILED", "CANCELLED");

    private final RunRepository runs;
    private final FindingRepository findings;
    private final GeneratedArtifactRepository artifacts;
    private final VendorService vendors;
    private final JobQueue jobQueue;
    private final AppProperties props;

    public RunService(RunRepository runs, FindingRepository findings,
            GeneratedArtifactRepository artifacts, VendorService vendors, JobQueue jobQueue,
            AppProperties props) {
        this.runs = runs;
        this.findings = findings;
        this.artifacts = artifacts;
        this.vendors = vendors;
        this.jobQueue = jobQueue;
        this.props = props;
    }

    @Transactional
    public Run createRun(UUID userId, UUID vendorId, CreateRunRequest req) {
        vendors.getOwned(userId, vendorId);
        BigDecimal maxUsd = req.maxUsd() != null ? req.maxUsd() : props.run().maxUsd();
        Integer maxProbes = req.maxProbes() != null ? req.maxProbes() : props.run().maxProbes();

        Run run = new Run();
        run.setVendorId(vendorId);
        run.setTrigger("MANUAL");
        run.setStatus("PENDING_CONFIRM");
        run.setMaxUsd(maxUsd);
        run.setMaxProbes(maxProbes);
        run.setCostEstimateUsd(maxUsd); // the ceiling is the up-front estimate the user confirms
        return runs.save(run);
    }

    @Transactional
    public Run confirm(UUID userId, UUID runId) {
        Run run = getOwned(userId, runId);
        if (!"PENDING_CONFIRM".equals(run.getStatus())) {
            throw new ConflictException("run is not awaiting confirmation");
        }
        run.setStatus("CRAWLING");
        runs.save(run);
        vendors.recordLastRun(run.getVendorId(), runId); // so the vendor page can resume this run
        jobQueue.publish("RUN_PIPELINE", Map.of("run_id", runId.toString()));
        return run;
    }

    /** Re-run a failed run, continuing from its inference checkpoint (the engine skips crawl +
     *  infer when the checkpoint exists). Only a FAILED run can be resumed. */
    @Transactional
    public Run resume(UUID userId, UUID runId) {
        Run run = getOwned(userId, runId);
        if (!"FAILED".equals(run.getStatus())) {
            throw new ConflictException("only a failed run can be resumed");
        }
        run.setStatus("CRAWLING");
        run.setError(null);
        run.setCompletedAt(null);
        runs.save(run);
        vendors.recordLastRun(run.getVendorId(), runId);
        jobQueue.publish("RUN_PIPELINE", Map.of("run_id", runId.toString(), "resume", true));
        return run;
    }

    @Transactional
    public Run cancel(UUID userId, UUID runId) {
        Run run = getOwned(userId, runId);
        if (TERMINAL.contains(run.getStatus())) {
            throw new ConflictException("run is already in a terminal state");
        }
        run.setStatus("CANCELLED");
        return runs.save(run);
    }

    @Transactional(readOnly = true)
    public Run get(UUID userId, UUID runId) {
        return getOwned(userId, runId);
    }

    @Transactional(readOnly = true)
    public List<Finding> findings(UUID userId, UUID runId) {
        getOwned(userId, runId);
        return findings.findByRunIdOrderByCreatedAtDesc(runId);
    }

    @Transactional(readOnly = true)
    public List<GeneratedArtifact> artifacts(UUID userId, UUID runId) {
        getOwned(userId, runId);
        return artifacts.findByRunIdOrderByCreatedAtAsc(runId);
    }

    @Transactional(readOnly = true)
    public GeneratedArtifact artifact(UUID userId, UUID runId, UUID artifactId) {
        getOwned(userId, runId);
        return artifacts.findByIdAndRunId(artifactId, runId)
                .orElseThrow(() -> new NotFoundException("artifact not found"));
    }

    /** Load a run the user owns (its vendor belongs to them), else 404. */
    @Transactional(readOnly = true)
    public Run getOwned(UUID userId, UUID runId) {
        Run run = runs.findById(runId).orElseThrow(() -> new NotFoundException("run not found"));
        vendors.getOwned(userId, run.getVendorId()); // 404 if the vendor isn't the caller's
        return run;
    }

    /** Read just the current status of a run, in its own transaction (used by the SSE poller). */
    @Transactional(readOnly = true)
    public Run currentStatus(UUID runId) {
        return runs.findById(runId).orElse(null);
    }
}
