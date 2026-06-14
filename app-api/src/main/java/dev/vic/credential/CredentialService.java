package dev.vic.credential;

import dev.vic.vendor.VendorService;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CredentialService {

    private final SandboxCredentialRepository repo;
    private final VendorService vendors;
    private final EnvelopeCrypto crypto;

    public CredentialService(
            SandboxCredentialRepository repo, VendorService vendors, EnvelopeCrypto crypto) {
        this.repo = repo;
        this.vendors = vendors;
        this.crypto = crypto;
    }

    /** Encrypt and store one credential per vendor (replacing any existing). AAD = owner user id. */
    @Transactional
    public void store(UUID userId, UUID vendorId, String value) {
        vendors.getOwned(userId, vendorId); // 404 if the vendor isn't the caller's
        repo.deleteByVendorId(vendorId);
        byte[] blob = crypto.encrypt(userId.toString(), value.getBytes(StandardCharsets.UTF_8));
        repo.save(new SandboxCredential(vendorId, blob, crypto.keyId()));
    }

    @Transactional
    public void delete(UUID userId, UUID vendorId) {
        vendors.getOwned(userId, vendorId);
        repo.deleteByVendorId(vendorId);
    }
}
