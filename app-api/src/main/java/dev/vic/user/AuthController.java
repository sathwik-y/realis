package dev.vic.user;

import dev.vic.user.dto.CreateTokenRequest;
import dev.vic.user.dto.LoginRequest;
import dev.vic.user.dto.RefreshRequest;
import dev.vic.user.dto.SignupRequest;
import dev.vic.user.dto.TokenCreatedResponse;
import dev.vic.user.dto.TokenResponse;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/auth")
public class AuthController {

    private final AuthService auth;
    private final ApiTokenService apiTokens;

    public AuthController(AuthService auth, ApiTokenService apiTokens) {
        this.auth = auth;
        this.apiTokens = apiTokens;
    }

    @PostMapping("/signup")
    public TokenResponse signup(@Valid @RequestBody SignupRequest req) {
        return auth.signup(req.email(), req.password());
    }

    @PostMapping("/login")
    public TokenResponse login(@Valid @RequestBody LoginRequest req) {
        return auth.login(req.email(), req.password());
    }

    @PostMapping("/refresh")
    public TokenResponse refresh(@Valid @RequestBody RefreshRequest req) {
        return auth.refresh(req.refreshToken());
    }

    /** Mint a scripting token (requires auth). Returns the plaintext exactly once. */
    @PostMapping("/tokens")
    public TokenCreatedResponse createToken(
            @AuthenticationPrincipal UUID userId,
            @RequestBody(required = false) CreateTokenRequest req) {
        String name = req != null ? req.name() : null;
        ApiTokenService.Created created = apiTokens.create(userId, name);
        return new TokenCreatedResponse(created.id(), created.token());
    }
}
