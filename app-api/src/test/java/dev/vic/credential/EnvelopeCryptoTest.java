package dev.vic.credential;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import dev.vic.config.AppProperties;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.jupiter.api.Test;

class EnvelopeCryptoTest {

    // 32 zero bytes — fine for a unit test.
    private static final String KEY = Base64.getEncoder().encodeToString(new byte[32]);

    private final EnvelopeCrypto crypto =
            new EnvelopeCrypto(new AppProperties("app", "jwt", KEY, null, null, null));

    @Test
    void roundTrip() {
        byte[] blob = crypto.encrypt("user-1", "sk_test_secret".getBytes(StandardCharsets.UTF_8));
        assertThat(new String(crypto.decrypt("user-1", blob), StandardCharsets.UTF_8))
                .isEqualTo("sk_test_secret");
    }

    @Test
    void decryptWithWrongUserFails() {
        byte[] blob = crypto.encrypt("user-1", "x".getBytes(StandardCharsets.UTF_8));
        assertThatThrownBy(() -> crypto.decrypt("user-2", blob))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void headerMatchesContract() {
        byte[] blob = crypto.encrypt("u", "x".getBytes(StandardCharsets.UTF_8));
        assertThat(blob[0]).isEqualTo((byte) 'V');
        assertThat(blob[1]).isEqualTo((byte) 'C');
        assertThat(blob[2]).isEqualTo((byte) 1); // version
        assertThat(blob[3]).isEqualTo((byte) 1); // scheme = local
        assertThat(crypto.keyId()).isEqualTo("local-v1");
    }

    @Test
    void eachEncryptionIsUnique() {
        byte[] a = crypto.encrypt("u", "same".getBytes(StandardCharsets.UTF_8));
        byte[] b = crypto.encrypt("u", "same".getBytes(StandardCharsets.UTF_8));
        assertThat(a).isNotEqualTo(b); // fresh DEK + nonces each time
    }
}
