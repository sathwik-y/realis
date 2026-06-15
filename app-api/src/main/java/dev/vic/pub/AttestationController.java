package dev.vic.pub;

import dev.vic.engine.EngineClient;
import dev.vic.error.ApiExceptions.NotFoundException;
import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Trustless attestation surface: download a finding's signed bundle, or verify any bundle. */
@RestController
@RequestMapping("/public")
public class AttestationController {

    private final PublicFindingService findings;
    private final EngineClient engine;

    public AttestationController(PublicFindingService findings, EngineClient engine) {
        this.findings = findings;
        this.engine = engine;
    }

    /** Redirect to a presigned download of the finding's attestation bundle. */
    @GetMapping("/findings/{id}/attestation")
    public ResponseEntity<Void> download(@PathVariable UUID id) {
        PublicFinding pf = findings.get(id);
        if (pf.getAttestationS3Key() == null) {
            throw new NotFoundException("no attestation for this finding");
        }
        String url = engine.presign(pf.getAttestationS3Key());
        if (url == null) {
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).build();
        }
        return ResponseEntity.status(HttpStatus.FOUND).location(URI.create(url)).build();
    }

    /** Verify a bundle (file name -> text content) offline-equivalently via the canonical verifier. */
    @PostMapping("/attestations/verify")
    public Map<String, Boolean> verify(@RequestBody Map<String, String> files) {
        return Map.of("valid", engine.verifyAttestation(files));
    }
}
