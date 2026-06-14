package dev.vic.vendor;

import dev.vic.vendor.dto.CreateVendorRequest;
import dev.vic.vendor.dto.VendorResponse;
import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/vendors")
public class VendorController {

    private final VendorService vendors;

    public VendorController(VendorService vendors) {
        this.vendors = vendors;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public VendorResponse create(
            @AuthenticationPrincipal UUID userId,
            @Valid @RequestBody CreateVendorRequest req) {
        return VendorResponse.from(vendors.create(userId, req));
    }

    @GetMapping
    public List<VendorResponse> list(@AuthenticationPrincipal UUID userId) {
        return vendors.list(userId).stream().map(VendorResponse::from).toList();
    }

    @GetMapping("/{vendorId}")
    public VendorResponse get(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId) {
        return VendorResponse.from(vendors.getOwned(userId, vendorId));
    }

    @DeleteMapping("/{vendorId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId) {
        vendors.delete(userId, vendorId);
    }
}
