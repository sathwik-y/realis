package dev.vic.pub;

import dev.vic.pub.dto.PublicFindingResponse;
import dev.vic.pub.dto.UpvoteResponse;
import dev.vic.pub.dto.VendorStatResponse;
import jakarta.servlet.http.HttpServletRequest;
import java.util.List;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** The public moat: an unauthenticated, searchable index of verified docs-vs-reality findings. */
@RestController
@RequestMapping("/public")
public class PublicFindingController {

    private final PublicFindingService findings;

    public PublicFindingController(PublicFindingService findings) {
        this.findings = findings;
    }

    @GetMapping("/findings")
    public List<PublicFindingResponse> list(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) String vendor,
            @RequestParam(required = false) String severity,
            @RequestParam(defaultValue = "50") int limit) {
        return findings.search(q, vendor, severity, clamp(limit)).stream()
                .map(PublicFindingResponse::from).toList();
    }

    @GetMapping("/findings/{id}")
    public PublicFindingResponse get(@PathVariable UUID id) {
        return PublicFindingResponse.from(findings.get(id));
    }

    @GetMapping("/vendors")
    public List<VendorStatResponse> vendors() {
        return findings.vendors().stream().map(VendorStatResponse::from).toList();
    }

    @GetMapping("/leaderboard")
    public List<VendorStatResponse> leaderboard(@RequestParam(defaultValue = "10") int limit) {
        return findings.leaderboard(clamp(limit)).stream().map(VendorStatResponse::from).toList();
    }

    @PostMapping("/findings/{id}/upvote")
    public UpvoteResponse upvote(@PathVariable UUID id, HttpServletRequest request) {
        PublicFinding pf = findings.upvote(id, clientIp(request));
        return new UpvoteResponse(pf.getId(), pf.getUpvotes());
    }

    @GetMapping(value = "/vendors/{name}/rss", produces = "application/rss+xml;charset=UTF-8")
    public String rss(@PathVariable String name) {
        return RssWriter.feed(name, findings.forVendor(name, 50));
    }

    private static int clamp(int limit) {
        return Math.max(1, Math.min(limit, 200));
    }

    private static String clientIp(HttpServletRequest request) {
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.isBlank()) {
            return forwarded.split(",")[0].trim();
        }
        return request.getRemoteAddr();
    }
}
