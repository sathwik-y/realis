package dev.vic.queue;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import dev.vic.config.AppProperties;
import java.time.Instant;
import java.util.Map;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamRecords;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

/**
 * Producer side of the job queue. Publishes the envelope defined in contracts/jobs/ to a Redis
 * stream; the Python engine consumes it. One stream field {@code body} holds the JSON envelope.
 */
@Component
public class JobQueue {

    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final String stream;

    public JobQueue(StringRedisTemplate redis, ObjectMapper mapper, AppProperties props) {
        this.redis = redis;
        this.mapper = mapper;
        this.stream = props.queue().stream();
    }

    public String publish(String type, Map<String, Object> payload) {
        Map<String, Object> envelope = Map.of(
                "type", type,
                "version", 1,
                "payload", payload,
                "enqueued_at", Instant.now().toString());
        String body;
        try {
            body = mapper.writeValueAsString(envelope);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("could not serialize job " + type, e);
        }
        RecordId id = redis.opsForStream()
                .add(StreamRecords.newRecord().in(stream).ofMap(Map.of("body", body)));
        return id == null ? null : id.getValue();
    }
}
