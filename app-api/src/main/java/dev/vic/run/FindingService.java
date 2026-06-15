package dev.vic.run;

import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.queue.JobQueue;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** A finding's user-facing lifecycle: promote it to the public index, or dispute/dismiss it. */
@Service
public class FindingService {

    private final FindingRepository findings;
    private final RunService runs;
    private final JobQueue jobQueue;

    public FindingService(FindingRepository findings, RunService runs, JobQueue jobQueue) {
        this.findings = findings;
        this.runs = runs;
        this.jobQueue = jobQueue;
    }

    /** Enqueue PUBLISH_FINDING; the engine redacts, screens, embeds, and attests it. */
    @Transactional
    public Finding promote(UUID userId, UUID findingId) {
        Finding f = owned(userId, findingId);
        jobQueue.publish("PUBLISH_FINDING", Map.of("finding_id", findingId.toString()));
        return f;
    }

    @Transactional
    public Finding dispute(UUID userId, UUID findingId) {
        Finding f = owned(userId, findingId);
        f.setUserStatus("DISPUTED");
        return findings.save(f);
    }

    @Transactional
    public Finding dismiss(UUID userId, UUID findingId) {
        Finding f = owned(userId, findingId);
        f.setUserStatus("DISMISSED");
        return findings.save(f);
    }

    private Finding owned(UUID userId, UUID findingId) {
        Finding f = findings.findById(findingId)
                .orElseThrow(() -> new NotFoundException("finding not found"));
        runs.getOwned(userId, f.getRunId()); // 404 unless the finding's run belongs to the caller
        return f;
    }
}
