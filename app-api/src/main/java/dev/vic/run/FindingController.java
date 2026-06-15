package dev.vic.run;

import dev.vic.run.dto.FindingResponse;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/findings/{findingId}")
public class FindingController {

    private final FindingService findings;

    public FindingController(FindingService findings) {
        this.findings = findings;
    }

    @PostMapping("/promote-to-public")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public FindingResponse promote(
            @AuthenticationPrincipal UUID userId, @PathVariable UUID findingId) {
        return FindingResponse.from(findings.promote(userId, findingId));
    }

    @PostMapping("/dispute")
    public FindingResponse dispute(
            @AuthenticationPrincipal UUID userId, @PathVariable UUID findingId) {
        return FindingResponse.from(findings.dispute(userId, findingId));
    }

    @PostMapping("/dismiss")
    public FindingResponse dismiss(
            @AuthenticationPrincipal UUID userId, @PathVariable UUID findingId) {
        return FindingResponse.from(findings.dismiss(userId, findingId));
    }
}
