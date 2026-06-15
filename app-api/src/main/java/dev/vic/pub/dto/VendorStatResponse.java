package dev.vic.pub.dto;

import dev.vic.pub.PublicFindingRepository.VendorStat;

public record VendorStatResponse(String vendorName, long findingCount) {

    public static VendorStatResponse from(VendorStat s) {
        return new VendorStatResponse(s.getVendorName(), s.getFindingCount());
    }
}
