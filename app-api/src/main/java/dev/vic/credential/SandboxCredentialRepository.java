package dev.vic.credential;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface SandboxCredentialRepository extends JpaRepository<SandboxCredential, UUID> {
    void deleteByVendorId(UUID vendorId);

    boolean existsByVendorId(UUID vendorId);
}
