package dev.vic.user;

import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.user.dto.MeResponse;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MeController {

    private final UserRepository users;
    private final UserLlmKeyService llmKeys;

    public MeController(UserRepository users, UserLlmKeyService llmKeys) {
        this.users = users;
        this.llmKeys = llmKeys;
    }

    @GetMapping("/me")
    public MeResponse me(@AuthenticationPrincipal UUID userId) {
        User user = users.findById(userId)
                .orElseThrow(() -> new NotFoundException("user not found"));
        return new MeResponse(user.getId(), user.getEmail(), user.getPlan(),
                llmKeys.hasActive(userId), user.getCreatedAt());
    }
}
