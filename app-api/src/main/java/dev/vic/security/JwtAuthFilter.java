package dev.vic.security;

import dev.vic.user.ApiTokenService;
import io.jsonwebtoken.JwtException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import java.util.UUID;
import org.springframework.lang.NonNull;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** Authenticates a request from either a JWT access token or a {@code vic_}-prefixed API token.
 *  On success the principal is the user's UUID, consumable via {@code @AuthenticationPrincipal}. */
@Component
public class JwtAuthFilter extends OncePerRequestFilter {

    private final JwtService jwt;
    private final ApiTokenService apiTokens;

    public JwtAuthFilter(JwtService jwt, ApiTokenService apiTokens) {
        this.jwt = jwt;
        this.apiTokens = apiTokens;
    }

    @Override
    protected void doFilterInternal(
            @NonNull HttpServletRequest request,
            @NonNull HttpServletResponse response,
            @NonNull FilterChain chain) throws ServletException, IOException {

        String header = request.getHeader("Authorization");
        if (header != null && header.startsWith("Bearer ")
                && SecurityContextHolder.getContext().getAuthentication() == null) {
            UUID userId = resolve(header.substring(7));
            if (userId != null) {
                var auth = new UsernamePasswordAuthenticationToken(userId, null, List.of());
                auth.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
                SecurityContextHolder.getContext().setAuthentication(auth);
            }
        }
        chain.doFilter(request, response);
    }

    /** Re-authenticate on async dispatches too, so SSE endpoints (e.g. /runs/{id}/events) keep
     *  their principal when the async result is dispatched back through the filter chain. */
    @Override
    protected boolean shouldNotFilterAsyncDispatch() {
        return false;
    }

    private UUID resolve(String token) {
        if (token.startsWith("vic_")) {
            return apiTokens.resolveUserId(token).orElse(null);
        }
        try {
            return jwt.parseSubject(token, "access");
        } catch (JwtException | IllegalArgumentException e) {
            return null;
        }
    }
}
