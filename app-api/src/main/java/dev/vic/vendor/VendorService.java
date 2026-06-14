package dev.vic.vendor;

import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.vendor.dto.CreateVendorRequest;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class VendorService {

    private final VendorRepository vendors;

    public VendorService(VendorRepository vendors) {
        this.vendors = vendors;
    }

    @Transactional
    public Vendor create(UUID userId, CreateVendorRequest req) {
        Vendor v = new Vendor();
        v.setUserId(userId);
        v.setName(req.name());
        v.setDocsUrl(req.docsUrl());
        v.setSandboxBaseUrl(req.sandboxBaseUrl());
        v.setProdBaseUrl(req.prodBaseUrl());
        v.setAuthType(req.authType() == null ? "UNKNOWN" : req.authType());
        return vendors.save(v);
    }

    @Transactional(readOnly = true)
    public List<Vendor> list(UUID userId) {
        return vendors.findAllByUserIdOrderByCreatedAtDesc(userId);
    }

    /** Fetch a vendor the user owns, or 404. Used by credential/endpoint controllers too. */
    @Transactional(readOnly = true)
    public Vendor getOwned(UUID userId, UUID vendorId) {
        return vendors.findByIdAndUserId(vendorId, userId)
                .orElseThrow(() -> new NotFoundException("vendor not found"));
    }

    @Transactional
    public void delete(UUID userId, UUID vendorId) {
        Vendor v = getOwned(userId, vendorId);
        vendors.delete(v); // FK cascades remove runs, documents, endpoints, credentials, ...
    }
}
