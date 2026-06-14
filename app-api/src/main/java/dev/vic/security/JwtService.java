package dev.vic.security;

import dev.vic.config.AppProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import java.time.Instant;
import java.util.Base64;
import java.util.Date;
import java.util.UUID;
import javax.crypto.SecretKey;
import org.springframework.stereotype.Service;

/** Issues and verifies stateless JWTs. Access tokens authorize requests; refresh tokens mint
 *  new access tokens. Signed HS256 with the base64 `vic.jwt-secret`. */
@Service
public class JwtService {

    private static final long ACCESS_TTL_SECONDS = 30 * 60;            // 30 minutes
    private static final long REFRESH_TTL_SECONDS = 14L * 24 * 60 * 60; // 14 days

    private final SecretKey key;

    public JwtService(AppProperties props) {
        this.key = Keys.hmacShaKeyFor(Base64.getDecoder().decode(props.jwtSecret()));
    }

    public String generateAccess(UUID userId) {
        return generate(userId, "access", ACCESS_TTL_SECONDS);
    }

    public String generateRefresh(UUID userId) {
        return generate(userId, "refresh", REFRESH_TTL_SECONDS);
    }

    public long accessTtlSeconds() {
        return ACCESS_TTL_SECONDS;
    }

    /** Returns the user id for a valid token of the expected {@code type}, else throws. */
    public UUID parseSubject(String token, String expectedType) {
        Claims claims = Jwts.parser().verifyWith(key).build().parseSignedClaims(token).getPayload();
        if (!expectedType.equals(claims.get("type", String.class))) {
            throw new io.jsonwebtoken.JwtException("wrong token type");
        }
        return UUID.fromString(claims.getSubject());
    }

    private String generate(UUID userId, String type, long ttlSeconds) {
        Instant now = Instant.now();
        return Jwts.builder()
                .subject(userId.toString())
                .claim("type", type)
                .issuedAt(Date.from(now))
                .expiration(Date.from(now.plusSeconds(ttlSeconds)))
                .signWith(key)
                .compact();
    }
}
