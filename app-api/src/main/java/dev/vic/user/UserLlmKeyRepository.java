package dev.vic.user;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface UserLlmKeyRepository extends JpaRepository<UserLlmKey, UUID> {

    List<UserLlmKey> findAllByUserIdOrderByCreatedAtAsc(UUID userId);

    Optional<UserLlmKey> findByIdAndUserId(UUID id, UUID userId);

    boolean existsByUserIdAndActiveTrue(UUID userId);

    boolean existsByUserIdAndName(UUID userId, String name);
}
