package dev.vic.run;

import dev.vic.engine.EngineClient;
import dev.vic.run.dto.ArtifactResponse;
import dev.vic.run.dto.CreateRunRequest;
import dev.vic.run.dto.FindingResponse;
import dev.vic.run.dto.RunResponse;
import jakarta.validation.Valid;
import java.io.IOException;
import java.net.URI;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
public class RunController {

    private static final long SSE_TIMEOUT_MS = 120_000L;
    private static final long POLL_INTERVAL_MS = 1_000L;

    private final RunService runs;
    private final AsyncTaskExecutor executor;
    private final EngineClient engine;

    public RunController(
            RunService runs, AsyncTaskExecutor applicationTaskExecutor, EngineClient engine) {
        this.runs = runs;
        this.executor = applicationTaskExecutor;
        this.engine = engine;
    }

    @PostMapping("/vendors/{vendorId}/runs")
    @ResponseStatus(HttpStatus.CREATED)
    public RunResponse create(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId,
            @Valid @RequestBody(required = false) CreateRunRequest req) {
        CreateRunRequest body = req != null ? req : new CreateRunRequest(null, null);
        return RunResponse.from(runs.createRun(userId, vendorId, body));
    }

    @PostMapping("/runs/{runId}/confirm")
    public RunResponse confirm(@AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return RunResponse.from(runs.confirm(userId, runId));
    }

    @GetMapping("/runs/{runId}")
    public RunResponse get(@AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return RunResponse.from(runs.get(userId, runId));
    }

    @PostMapping("/runs/{runId}/cancel")
    public RunResponse cancel(@AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return RunResponse.from(runs.cancel(userId, runId));
    }

    @PostMapping("/runs/{runId}/resume")
    public RunResponse resume(@AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return RunResponse.from(runs.resume(userId, runId));
    }

    @GetMapping("/runs/{runId}/findings")
    public List<FindingResponse> findings(
            @AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return runs.findings(userId, runId).stream().map(FindingResponse::from).toList();
    }

    @GetMapping("/runs/{runId}/artifacts")
    public List<ArtifactResponse> artifacts(
            @AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        return runs.artifacts(userId, runId).stream().map(ArtifactResponse::from).toList();
    }

    /** Redirect to a presigned download of one of the run's artifacts (e.g. the SDK bundle). */
    @GetMapping("/runs/{runId}/artifacts/{artifactId}/download")
    public ResponseEntity<Void> downloadArtifact(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID runId,
            @PathVariable UUID artifactId) {
        String key = runs.artifact(userId, runId, artifactId).getS3Key();
        String url = engine.presign(key);
        if (url == null) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).build();
        }
        return ResponseEntity.status(HttpStatus.FOUND).location(URI.create(url)).build();
    }

    /**
     * Live run progress. Polls the run's status once a second and emits on change, completing when
     * the run reaches a terminal state (poll-based SSE keeps it to Postgres — no extra infra).
     */
    @GetMapping("/runs/{runId}/events")
    public SseEmitter events(@AuthenticationPrincipal UUID userId, @PathVariable UUID runId) {
        runs.get(userId, runId); // ownership check up front (404 before we open the stream)
        SseEmitter emitter = new SseEmitter(SSE_TIMEOUT_MS);
        executor.execute(() -> stream(runId, emitter));
        return emitter;
    }

    private void stream(UUID runId, SseEmitter emitter) {
        String last = null;
        try {
            for (int i = 0; i < SSE_TIMEOUT_MS / POLL_INTERVAL_MS; i++) {
                Run run = runs.currentStatus(runId);
                if (run == null) {
                    break;
                }
                if (!run.getStatus().equals(last)) {
                    last = run.getStatus();
                    emitter.send(SseEmitter.event().name("status").data(payload(run)));
                }
                if (RunService.TERMINAL.contains(run.getStatus())) {
                    emitter.complete();
                    return;
                }
                Thread.sleep(POLL_INTERVAL_MS);
            }
            emitter.complete();
        } catch (IOException | InterruptedException e) {
            emitter.completeWithError(e);
        }
    }

    private Map<String, Object> payload(Run run) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("status", run.getStatus());
        out.put("progress", run.getProgress());
        out.put("costActualUsd", run.getCostActualUsd());
        return out;
    }
}
