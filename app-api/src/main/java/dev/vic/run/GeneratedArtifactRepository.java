package dev.vic.run;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface GeneratedArtifactRepository extends JpaRepository<GeneratedArtifact, UUID> {
    List<GeneratedArtifact> findByRunIdOrderByCreatedAtAsc(UUID runId);

    Optional<GeneratedArtifact> findByIdAndRunId(UUID id, UUID runId);
}
