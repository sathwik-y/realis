package dev.vic.user;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.OffsetDateTime;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ApiTokenService {

    private static final SecureRandom RANDOM = new SecureRandom();

    private final ApiTokenRepository repo;

    public ApiTokenService(ApiTokenRepository repo) {
        this.repo = repo;
    }

    /** The plaintext token (shown once) plus its stored id. */
    public record Created(String token, UUID id) {}

    @Transactional
    public Created create(UUID userId, String name) {
        byte[] raw = new byte[32];
        RANDOM.nextBytes(raw);
        String token = "vic_" + Base64.getUrlEncoder().withoutPadding().encodeToString(raw);
        ApiToken entity = new ApiToken(userId, sha256(token), name);
        repo.save(entity);
        return new Created(token, entity.getId());
    }

    @Transactional
    public Optional<UUID> resolveUserId(String token) {
        return repo.findByTokenHash(sha256(token)).map(t -> {
            t.setLastUsedAt(OffsetDateTime.now());
            return t.getUserId();
        });
    }

    private static String sha256(String s) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(md.digest(s.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
