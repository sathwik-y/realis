package dev.vic.schedule;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;
import org.junit.jupiter.api.Test;

class RerunSchedulerTest {

    @Test
    void dueWhenNextFireHasPassed() {
        OffsetDateTime now = OffsetDateTime.now();
        OffsetDateTime baseline = now.minusHours(2);
        // hourly at minute 0: next fire after baseline is <= 1h later, i.e. in the past
        assertThat(RerunScheduler.isDue("0 0 * * * *", baseline, now)).isTrue();
    }

    @Test
    void notDueWhenNextFireInFuture() {
        OffsetDateTime now = OffsetDateTime.now();
        // monthly on the 1st: next fire is up to ~31 days away, comfortably in the future
        assertThat(RerunScheduler.isDue("0 0 0 1 * *", now, now)).isFalse();
    }

    @Test
    void invalidCronIsNotDue() {
        OffsetDateTime now = OffsetDateTime.now();
        assertThat(RerunScheduler.isDue("not a cron", now.minusDays(1), now)).isFalse();
    }
}
