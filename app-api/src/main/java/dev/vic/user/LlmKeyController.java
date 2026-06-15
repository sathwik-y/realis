package dev.vic.user;

import dev.vic.user.dto.StoreLlmKeyRequest;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/me/llm-key")
public class LlmKeyController {

    private final LlmKeyService keys;

    public LlmKeyController(LlmKeyService keys) {
        this.keys = keys;
    }

    @PutMapping
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void store(
            @AuthenticationPrincipal UUID userId, @Valid @RequestBody StoreLlmKeyRequest req) {
        keys.store(userId, req.key());
    }

    @DeleteMapping
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void clear(@AuthenticationPrincipal UUID userId) {
        keys.clear(userId);
    }
}
