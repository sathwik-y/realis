package dev.vic.credential;

import static org.assertj.core.api.Assertions.assertThat;

import dev.vic.config.AppProperties;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.jupiter.api.Test;

/** Proves the Java envelope is byte-compatible with the Python engine's LocalEnvelopeKeyManager.
 *  Java must decrypt what Python encrypts (creds are stored by Java, decrypted by Python at probe
 *  time). KEY = base64 of bytes 0..31; fixture produced by the engine's keymanager. */
class CrossLangEnvelopeTest {

    private static final String KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=";
    private static final String PYTHON_BLOB =
            "VkMBAQA8m4rpNzclh6dIwiqsTKm4KrugFGWpnOg+YsU+cSJ/ZY6+w/yi/ojQ0t3LvA0Hi9NA8PbuoGO"
            + "cDXwupY7AlxWxsOgChvC4XYkB8kVrsCCdYVgN/lCGt9X1N4bDSXnkc12f3lG1XZq4sZ1lAyuN083ikQ==";

    private final EnvelopeCrypto crypto =
            new EnvelopeCrypto(new AppProperties("a", "j", KEY, null, null, null));

    @Test
    void javaDecryptsPythonProducedBlob() {
        byte[] blob = Base64.getDecoder().decode(PYTHON_BLOB);
        String plaintext = new String(crypto.decrypt("user-xyz", blob), StandardCharsets.UTF_8);
        assertThat(plaintext).isEqualTo("sk_live_python_made_this");
    }

    @Test
    void emitJavaBlobForPythonCheck() {
        byte[] blob = crypto.encrypt("user-xyz", "sk_live_java_made_this".getBytes(StandardCharsets.UTF_8));
        System.out.println("JAVA_BLOB_B64=" + Base64.getEncoder().encodeToString(blob));
        assertThat(new String(crypto.decrypt("user-xyz", blob), StandardCharsets.UTF_8))
                .isEqualTo("sk_live_java_made_this");
    }
}
