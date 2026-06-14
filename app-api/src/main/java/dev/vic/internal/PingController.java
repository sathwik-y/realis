package dev.vic.internal;

import dev.vic.queue.JobQueue;
import java.util.Map;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Liveness round-trip across the two planes: publish a PING job, then wait for the engine to
 * write its ack key in Redis. Proves Java → queue → Python → Redis → Java end to end.
 */
@RestController
@RequestMapping("/internal")
public class PingController {

    private final JobQueue jobQueue;
    private final StringRedisTemplate redis;

    public PingController(JobQueue jobQueue, StringRedisTemplate redis) {
        this.jobQueue = jobQueue;
        this.redis = redis;
    }

    @PostMapping("/ping")
    public Map<String, Object> ping() throws InterruptedException {
        String nonce = UUID.randomUUID().toString();
        jobQueue.publish("PING", Map.of("nonce", nonce));
        String ackKey = "vic:ping:ack:" + nonce;
        boolean acked = false;
        for (int i = 0; i < 50; i++) { // poll up to ~5s
            if (redis.opsForValue().get(ackKey) != null) {
                acked = true;
                break;
            }
            Thread.sleep(100);
        }
        return Map.of("nonce", nonce, "acked", acked);
    }
}
