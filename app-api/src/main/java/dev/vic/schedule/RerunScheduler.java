package dev.vic.schedule;

import dev.vic.queue.JobQueue;
import dev.vic.run.Run;
import dev.vic.run.RunRepository;
import dev.vic.vendor.Vendor;
import dev.vic.vendor.VendorRepository;
import java.time.OffsetDateTime;
import java.util.Map;
import java.util.Set;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.support.CronExpression;
import org.springframework.stereotype.Component;

/**
 * Evaluates each vendor's cron on a poll and enqueues a SCHEDULED_RERUN when due. Uses the last
 * run's time as the baseline and skips vendors with a run already in flight, so it won't double-fire.
 */
@Component
public class RerunScheduler {

    static final Set<String> ACTIVE = Set.of(
            "PENDING_CONFIRM", "CRAWLING", "INFERRING", "PROBING", "VERIFYING", "EMITTING");

    private final VendorRepository vendors;
    private final RunRepository runs;
    private final JobQueue jobQueue;

    public RerunScheduler(VendorRepository vendors, RunRepository runs, JobQueue jobQueue) {
        this.vendors = vendors;
        this.runs = runs;
        this.jobQueue = jobQueue;
    }

    @Scheduled(fixedDelayString = "${vic.scheduler.poll-ms:60000}")
    public void tick() {
        OffsetDateTime now = OffsetDateTime.now();
        for (Vendor v : vendors.findByScheduleCronIsNotNull()) {
            if (runs.countByVendorIdAndStatusIn(v.getId(), ACTIVE) > 0) {
                continue;
            }
            OffsetDateTime baseline = runs.findTopByVendorIdOrderByCreatedAtDesc(v.getId())
                    .map(Run::getCreatedAt)
                    .orElse(v.getCreatedAt());
            if (isDue(v.getScheduleCron(), baseline, now)) {
                jobQueue.publish("SCHEDULED_RERUN", Map.of("vendor_id", v.getId().toString()));
            }
        }
    }

    /** True if the next cron fire after {@code baseline} is at/before {@code now}. */
    static boolean isDue(String cron, OffsetDateTime baseline, OffsetDateTime now) {
        try {
            OffsetDateTime next = CronExpression.parse(cron).next(baseline);
            return next != null && !next.isAfter(now);
        } catch (RuntimeException e) {
            return false;
        }
    }
}
