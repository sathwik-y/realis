package dev.vic.vendor;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface VendorRepository extends JpaRepository<Vendor, UUID> {
    List<Vendor> findAllByUserIdOrderByCreatedAtDesc(UUID userId);

    Optional<Vendor> findByIdAndUserId(UUID id, UUID userId);

    List<Vendor> findByScheduleCronIsNotNull();
}
