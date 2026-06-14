package dev.vic.endpointcat;

import dev.vic.endpointcat.dto.EndpointResponse;
import dev.vic.endpointcat.dto.UpdateEndpointPolicyRequest;
import jakarta.validation.Valid;
import java.util.List;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/vendors/{vendorId}/endpoints")
public class EndpointController {

    private final EndpointService endpoints;

    public EndpointController(EndpointService endpoints) {
        this.endpoints = endpoints;
    }

    @GetMapping
    public List<EndpointResponse> list(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId) {
        return endpoints.list(userId, vendorId).stream().map(EndpointResponse::from).toList();
    }

    @PatchMapping("/{endpointId}")
    public EndpointResponse updatePolicy(
            @AuthenticationPrincipal UUID userId,
            @PathVariable UUID vendorId,
            @PathVariable UUID endpointId,
            @Valid @RequestBody UpdateEndpointPolicyRequest req) {
        return EndpointResponse.from(
                endpoints.updatePolicy(userId, vendorId, endpointId, req.userPolicy()));
    }
}
