package dev.vic.endpointcat;

import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.vendor.VendorService;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EndpointService {

    private final EndpointRepository endpoints;
    private final VendorService vendors;

    public EndpointService(EndpointRepository endpoints, VendorService vendors) {
        this.endpoints = endpoints;
        this.vendors = vendors;
    }

    @Transactional(readOnly = true)
    public List<Endpoint> list(UUID userId, UUID vendorId) {
        vendors.getOwned(userId, vendorId);
        return endpoints.findAllByVendorIdOrderByPathAscMethodAsc(vendorId);
    }

    @Transactional
    public Endpoint updatePolicy(UUID userId, UUID vendorId, UUID endpointId, String policy) {
        vendors.getOwned(userId, vendorId);
        Endpoint endpoint = endpoints.findByIdAndVendorId(endpointId, vendorId)
                .orElseThrow(() -> new NotFoundException("endpoint not found"));
        endpoint.setUserPolicy(policy);
        return endpoints.save(endpoint);
    }
}
