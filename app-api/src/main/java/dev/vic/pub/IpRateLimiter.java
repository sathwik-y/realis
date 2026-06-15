package dev.vic.pub;

import java.time.Duration;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/**
 * A tiny in-memory fixed-window rate limiter keyed by client IP. Enough to keep anonymous public
 * actions (e.g. upvotes) from being trivially spammed; not a distributed limiter.
 */
@Component
public class IpRateLimiter {

    private static final int MAX_PER_WINDOW = 5;
    private static final long WINDOW_MS = Duration.ofMinutes(1).toMillis();

    private final Map<String, Window> windows = new ConcurrentHashMap<>();

    /** @return true if the action is allowed for this key right now. */
    public boolean tryAcquire(String key) {
        long now = System.currentTimeMillis();
        Window w = windows.compute(key, (k, existing) -> {
            if (existing == null || now - existing.start >= WINDOW_MS) {
                return new Window(now, 1);
            }
            existing.count++;
            return existing;
        });
        return w.count <= MAX_PER_WINDOW;
    }

    private static final class Window {
        final long start;
        int count;

        Window(long start, int count) {
            this.start = start;
            this.count = count;
        }
    }
}
