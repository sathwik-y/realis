package dev.vic.pub;

import dev.vic.engine.EngineClient;
import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.error.ApiExceptions.TooManyRequestsException;
import dev.vic.pub.PublicFindingRepository.VendorStat;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PublicFindingService {

    static final int DEFAULT_LIMIT = 50;

    private final PublicFindingRepository repo;
    private final EngineClient engine;
    private final IpRateLimiter rateLimiter;

    public PublicFindingService(
            PublicFindingRepository repo, EngineClient engine, IpRateLimiter rateLimiter) {
        this.repo = repo;
        this.engine = engine;
        this.rateLimiter = rateLimiter;
    }

    /**
     * List/search the public index. With no query it's a filtered recency feed; with a query it's
     * pgvector semantic search using a query vector from the engine, falling back to keyword
     * matching when the engine is unreachable.
     */
    @Transactional(readOnly = true)
    public List<PublicFinding> search(String q, String vendor, String severity, int limit) {
        Pageable page = PageRequest.of(0, limit);
        String vendorFilter = lowerOrEmpty(vendor);   // "" = no filter; matched case-insensitively
        String severityFilter = trimToEmpty(severity);
        if (q == null || q.isBlank()) {
            return repo.list(vendorFilter, severityFilter, page);
        }
        float[] vector = engine.embed(q);
        if (vector == null) {
            return repo.textSearch(q, vendorFilter, severityFilter, page);
        }
        return repo.semanticSearch(toVectorLiteral(vector), limit).stream()
                .filter(pf -> vendor == null || vendor.isBlank()
                        || pf.getVendorName().equalsIgnoreCase(vendor))
                .filter(pf -> severity == null || severity.isBlank()
                        || severity.equals(pf.getSeverity()))
                .toList();
    }

    @Transactional(readOnly = true)
    public PublicFinding get(UUID id) {
        return repo.findById(id).filter(pf -> !pf.isTakedown())
                .orElseThrow(() -> new NotFoundException("public finding not found"));
    }

    @Transactional(readOnly = true)
    public List<VendorStat> vendors() {
        return repo.vendorStats();
    }

    @Transactional(readOnly = true)
    public List<VendorStat> leaderboard(int limit) {
        return repo.leaderboard(PageRequest.of(0, limit));
    }

    @Transactional(readOnly = true)
    public List<PublicFinding> forVendor(String vendor, int limit) {
        return repo.list(lowerOrEmpty(vendor), "", PageRequest.of(0, limit));
    }

    @Transactional
    public PublicFinding upvote(UUID id, String clientIp) {
        if (!rateLimiter.tryAcquire("upvote:" + clientIp)) {
            throw new TooManyRequestsException("too many upvotes; slow down");
        }
        PublicFinding pf = get(id);
        pf.setUpvotes(pf.getUpvotes() + 1);
        return repo.save(pf);
    }

    static String lowerOrEmpty(String s) {
        return (s == null || s.isBlank()) ? "" : s.toLowerCase();
    }

    static String trimToEmpty(String s) {
        return (s == null || s.isBlank()) ? "" : s;
    }

    /** pgvector accepts the textual form "[f1,f2,...]" cast to vector. */
    static String toVectorLiteral(float[] v) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < v.length; i++) {
            if (i > 0) {
                sb.append(',');
            }
            sb.append(v[i]);
        }
        return sb.append(']').toString();
    }
}
