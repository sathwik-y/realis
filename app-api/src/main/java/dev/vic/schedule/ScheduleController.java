package dev.vic.schedule;

import dev.vic.vendor.VendorService;
import dev.vic.vendor.dto.VendorResponse;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/vendors/{vendorId}/schedule")
public class ScheduleController {

    public record UpdateScheduleRequest(String cron) {}

    private final VendorService vendors;

    public ScheduleController(VendorService vendors) {
        this.vendors = vendors;
    }

    /** Set or clear (null/blank cron) a vendor's re-crawl schedule. */
    @PutMapping
    public VendorResponse setSchedule(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId,
            @RequestBody UpdateScheduleRequest req) {
        return VendorResponse.from(vendors.setSchedule(userId, vendorId, req.cron()));
    }
}
