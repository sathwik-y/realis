package dev.vic.endpointcat;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface EndpointRepository extends JpaRepository<Endpoint, UUID> {
    List<Endpoint> findAllByVendorIdOrderByPathAscMethodAsc(UUID vendorId);

    Optional<Endpoint> findByIdAndVendorId(UUID id, UUID vendorId);
}
