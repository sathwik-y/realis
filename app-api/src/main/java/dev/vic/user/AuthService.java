package dev.vic.user;

import dev.vic.error.ApiExceptions.ConflictException;
import dev.vic.error.ApiExceptions.UnauthorizedException;
import dev.vic.security.JwtService;
import dev.vic.user.dto.TokenResponse;
import io.jsonwebtoken.JwtException;
import java.util.UUID;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthService {

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final JwtService jwt;

    public AuthService(UserRepository users, PasswordEncoder encoder, JwtService jwt) {
        this.users = users;
        this.encoder = encoder;
        this.jwt = jwt;
    }

    @Transactional
    public TokenResponse signup(String email, String password) {
        String normalized = email.toLowerCase();
        if (users.existsByEmail(normalized)) {
            throw new ConflictException("email already registered");
        }
        User user = new User(normalized, encoder.encode(password));
        users.save(user);
        return tokens(user.getId());
    }

    @Transactional(readOnly = true)
    public TokenResponse login(String email, String password) {
        User user = users.findByEmail(email.toLowerCase())
                .orElseThrow(() -> new UnauthorizedException("invalid email or password"));
        if (!encoder.matches(password, user.getPasswordHash())) {
            throw new UnauthorizedException("invalid email or password");
        }
        return tokens(user.getId());
    }

    public TokenResponse refresh(String refreshToken) {
        UUID userId;
        try {
            userId = jwt.parseSubject(refreshToken, "refresh");
        } catch (JwtException | IllegalArgumentException e) {
            throw new UnauthorizedException("invalid refresh token");
        }
        return tokens(userId);
    }

    private TokenResponse tokens(UUID userId) {
        return new TokenResponse(
                jwt.generateAccess(userId),
                jwt.generateRefresh(userId),
                "Bearer",
                jwt.accessTtlSeconds());
    }
}
