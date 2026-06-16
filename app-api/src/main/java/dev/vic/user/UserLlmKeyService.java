package dev.vic.user;

import dev.vic.credential.EnvelopeCrypto;
import dev.vic.error.ApiExceptions.ConflictException;
import dev.vic.error.ApiExceptions.NotFoundException;
import dev.vic.user.dto.CreateLlmKeyRequest;
import dev.vic.user.dto.UpdateLlmKeyRequest;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** CRUD for a user's named BYO LLM keys. Keys are envelope-encrypted at rest (AAD = user id),
 *  byte-compatible with the engine, and never returned in plaintext — only a masked preview. */
@Service
public class UserLlmKeyService {

    private final UserLlmKeyRepository repo;
    private final EnvelopeCrypto crypto;

    public UserLlmKeyService(UserLlmKeyRepository repo, EnvelopeCrypto crypto) {
        this.repo = repo;
        this.crypto = crypto;
    }

    @Transactional(readOnly = true)
    public List<UserLlmKey> list(UUID userId) {
        return repo.findAllByUserIdOrderByCreatedAtAsc(userId);
    }

    @Transactional
    public UserLlmKey create(UUID userId, CreateLlmKeyRequest req) {
        String provider = LlmProviders.detect(req.key());
        if (provider.isEmpty()) {
            throw new ConflictException("unrecognized key prefix (expected sk-ant-, sk-, AIza, or AQ.)");
        }
        if (repo.existsByUserIdAndName(userId, req.name())) {
            throw new ConflictException("a key with that name already exists");
        }
        UserLlmKey k = new UserLlmKey();
        k.setUserId(userId);
        k.setName(req.name());
        k.setProvider(provider);
        k.setModel(req.model() == null || req.model().isBlank()
                ? LlmProviders.defaultModel(provider)
                : req.model());
        k.setKeyEncrypted(crypto.encrypt(userId.toString(), req.key().getBytes(StandardCharsets.UTF_8)));
        k.setKeyPreview(LlmProviders.mask(req.key()));
        k.setActive(true);
        return repo.save(k);
    }

    @Transactional
    public UserLlmKey update(UUID userId, UUID id, UpdateLlmKeyRequest req) {
        UserLlmKey k = require(userId, id);
        if (req.isActive() != null) {
            k.setActive(req.isActive());
        }
        if (req.model() != null && !req.model().isBlank()) {
            k.setModel(req.model());
        }
        if (req.name() != null && !req.name().isBlank() && !req.name().equals(k.getName())) {
            if (repo.existsByUserIdAndName(userId, req.name())) {
                throw new ConflictException("a key with that name already exists");
            }
            k.setName(req.name());
        }
        return repo.save(k);
    }

    @Transactional
    public void delete(UUID userId, UUID id) {
        repo.delete(require(userId, id));
    }

    @Transactional(readOnly = true)
    public boolean hasActive(UUID userId) {
        return repo.existsByUserIdAndActiveTrue(userId);
    }

    private UserLlmKey require(UUID userId, UUID id) {
        return repo.findByIdAndUserId(id, userId)
                .orElseThrow(() -> new NotFoundException("llm key not found"));
    }
}
