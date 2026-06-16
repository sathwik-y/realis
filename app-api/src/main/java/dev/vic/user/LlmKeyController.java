package dev.vic.user;

import dev.vic.user.dto.CreateLlmKeyRequest;
import dev.vic.user.dto.LlmKeyResponse;
import dev.vic.user.dto.UpdateLlmKeyRequest;
import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** Manage the user's named BYO LLM keys. The active ones form the engine's rotation pool. */
@RestController
@RequestMapping("/me/llm-keys")
public class LlmKeyController {

    private final UserLlmKeyService keys;

    public LlmKeyController(UserLlmKeyService keys) {
        this.keys = keys;
    }

    @GetMapping
    public List<LlmKeyResponse> list(@AuthenticationPrincipal UUID userId) {
        return keys.list(userId).stream().map(LlmKeyResponse::from).toList();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public LlmKeyResponse create(
            @AuthenticationPrincipal UUID userId, @Valid @RequestBody CreateLlmKeyRequest req) {
        return LlmKeyResponse.from(keys.create(userId, req));
    }

    @PatchMapping("/{id}")
    public LlmKeyResponse update(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID id,
            @RequestBody UpdateLlmKeyRequest req) {
        return LlmKeyResponse.from(keys.update(userId, id, req));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@AuthenticationPrincipal UUID userId, @PathVariable UUID id) {
        keys.delete(userId, id);
    }
}
