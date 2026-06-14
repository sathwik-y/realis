package dev.vic.run;

import java.util.Collection;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface RunRepository extends JpaRepository<Run, UUID> {
    Optional<Run> findTopByVendorIdOrderByCreatedAtDesc(UUID vendorId);

    long countByVendorIdAndStatusIn(UUID vendorId, Collection<String> statuses);
}
