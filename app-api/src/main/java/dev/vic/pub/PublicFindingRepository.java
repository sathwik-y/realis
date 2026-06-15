package dev.vic.pub;

import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PublicFindingRepository extends JpaRepository<PublicFinding, UUID> {

    /** Recency feed with optional vendor/severity filters (empty string = no filter; vendor is
     *  matched case-insensitively, so the service passes it pre-lowercased). */
    @Query("SELECT pf FROM PublicFinding pf WHERE pf.takedown = false "
            + "AND (:vendor = '' OR lower(pf.vendorName) = :vendor) "
            + "AND (:severity = '' OR pf.severity = :severity) "
            + "ORDER BY pf.publishedAt DESC")
    List<PublicFinding> list(
            @Param("vendor") String vendor, @Param("severity") String severity, Pageable page);

    /** Keyword fallback when no query embedding is available. */
    @Query("SELECT pf FROM PublicFinding pf WHERE pf.takedown = false "
            + "AND (:vendor = '' OR lower(pf.vendorName) = :vendor) "
            + "AND (:severity = '' OR pf.severity = :severity) "
            + "AND (lower(pf.vendorName) LIKE lower(concat('%', :q, '%')) "
            + "  OR lower(pf.redactedClaimDocs) LIKE lower(concat('%', :q, '%')) "
            + "  OR lower(pf.redactedObservedReality) LIKE lower(concat('%', :q, '%'))) "
            + "ORDER BY pf.publishedAt DESC")
    List<PublicFinding> textSearch(
            @Param("q") String q, @Param("vendor") String vendor,
            @Param("severity") String severity, Pageable page);

    /** Semantic search: nearest by cosine distance over the pgvector embedding. */
    @Query(value = "SELECT * FROM public_findings WHERE is_takedown = false "
            + "AND embedding IS NOT NULL ORDER BY embedding <=> CAST(:qvec AS vector) LIMIT :lim",
            nativeQuery = true)
    List<PublicFinding> semanticSearch(@Param("qvec") String qvec, @Param("lim") int lim);

    @Query("SELECT pf.vendorName AS vendorName, COUNT(pf) AS findingCount FROM PublicFinding pf "
            + "WHERE pf.takedown = false GROUP BY pf.vendorName "
            + "ORDER BY COUNT(pf) DESC, pf.vendorName ASC")
    List<VendorStat> leaderboard(Pageable page);

    @Query("SELECT pf.vendorName AS vendorName, COUNT(pf) AS findingCount FROM PublicFinding pf "
            + "WHERE pf.takedown = false GROUP BY pf.vendorName ORDER BY pf.vendorName ASC")
    List<VendorStat> vendorStats();

    /** Read-model projection for leaderboard/vendor summaries. */
    interface VendorStat {
        String getVendorName();

        long getFindingCount();
    }
}
