package dev.vic.vendor;

import dev.vic.error.ApiExceptions.ConflictException;
import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.vendor.dto.CreateVendorRequest;
import java.util.List;
import java.util.UUID;
import org.springframework.scheduling.support.CronExpression;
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
    public Vendor setSchedule(UUID userId, UUID vendorId, String cron) {
        Vendor v = getOwned(userId, vendorId);
        if (cron != null && !cron.isBlank()) {
            if (!CronExpression.isValidExpression(cron)) {
                throw new ConflictException("invalid cron expression");
            }
            v.setScheduleCron(cron);
        } else {
            v.setScheduleCron(null);
        }
        return vendors.save(v);
    }

    @Transactional
    public void delete(UUID userId, UUID vendorId) {
        Vendor v = getOwned(userId, vendorId);
        vendors.delete(v); // FK cascades remove runs, documents, endpoints, credentials, ...
    }

    /** Point the vendor at its most recent run so the UI can resume it after navigation/re-login.
     *  Ownership is checked by the caller. */
    @Transactional
    public void recordLastRun(UUID vendorId, UUID runId) {
        vendors.findById(vendorId).ifPresent(v -> {
            v.setLastRunId(runId);
            vendors.save(v);
        });
    }
}
