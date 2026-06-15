package dev.vic.user;

import dev.vic.credential.EnvelopeCrypto;
import dev.vic.error.ApiExceptions.NotFoundException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Stores a user's bring-your-own LLM API key encrypted at rest; the engine decrypts it per run. */
@Service
public class LlmKeyService {

    private final UserRepository users;
    private final EnvelopeCrypto crypto;

    public LlmKeyService(UserRepository users, EnvelopeCrypto crypto) {
        this.users = users;
        this.crypto = crypto;
    }

    @Transactional
    public void store(UUID userId, String key) {
        User user = require(userId);
        user.setLlmApiKeyEncrypted(crypto.encrypt(userId.toString(), key.getBytes(StandardCharsets.UTF_8)));
        users.save(user);
    }

    @Transactional
    public void clear(UUID userId) {
        User user = require(userId);
        user.setLlmApiKeyEncrypted(null);
        users.save(user);
    }

    private User require(UUID userId) {
        return users.findById(userId).orElseThrow(() -> new NotFoundException("user not found"));
    }
}
