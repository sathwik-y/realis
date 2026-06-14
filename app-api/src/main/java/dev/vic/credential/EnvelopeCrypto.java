package dev.vic.credential;

import dev.vic.config.AppProperties;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.stereotype.Component;

/**
 * AES-256-GCM envelope encryption — the scheme=0x01 path of contracts/envelope.md. A fresh DEK
 * encrypts the plaintext; the master key wraps the DEK; the user id is the AAD. Byte-compatible
 * with the Python engine's LocalEnvelopeKeyManager, which decrypts at probe time.
 */
@Component
public class EnvelopeCrypto {

    private static final byte[] MAGIC = {'V', 'C'};
    private static final byte VERSION = 1;
    private static final byte SCHEME_LOCAL = 1;
    private static final int GCM_TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private final byte[] masterKey;

    public EnvelopeCrypto(AppProperties props) {
        this.masterKey = Base64.getDecoder().decode(props.masterKey());
        if (masterKey.length != 32) {
            throw new IllegalStateException("MASTER_KEY must decode to 32 bytes");
        }
    }

    public String keyId() {
        return "local-v1";
    }

    public byte[] encrypt(String userId, byte[] plaintext) {
        byte[] aad = userId.getBytes(StandardCharsets.UTF_8);

        byte[] dek = randomBytes(32);
        byte[] dataNonce = randomBytes(12);
        byte[] dataCt = gcm(Cipher.ENCRYPT_MODE, dek, dataNonce, aad, plaintext);

        byte[] dekNonce = randomBytes(12);
        byte[] wrapped = gcm(Cipher.ENCRYPT_MODE, masterKey, dekNonce, aad, dek); // 48 bytes
        int wrappedFullLen = dekNonce.length + wrapped.length;                    // 60

        return ByteBuffer.allocate(6 + wrappedFullLen + dataNonce.length + dataCt.length)
                .put(MAGIC).put(VERSION).put(SCHEME_LOCAL)
                .putShort((short) wrappedFullLen)
                .put(dekNonce).put(wrapped)
                .put(dataNonce).put(dataCt)
                .array();
    }

    public byte[] decrypt(String userId, byte[] blob) {
        ByteBuffer buf = ByteBuffer.wrap(blob);
        byte[] magic = new byte[2];
        buf.get(magic);
        buf.get(); // version
        buf.get(); // scheme
        int wrappedFullLen = buf.getShort() & 0xFFFF;
        byte[] wrappedFull = new byte[wrappedFullLen];
        buf.get(wrappedFull);
        byte[] dataNonce = new byte[12];
        buf.get(dataNonce);
        byte[] dataCt = new byte[buf.remaining()];
        buf.get(dataCt);

        byte[] aad = userId.getBytes(StandardCharsets.UTF_8);
        byte[] dekNonce = Arrays.copyOfRange(wrappedFull, 0, 12);
        byte[] wrapped = Arrays.copyOfRange(wrappedFull, 12, wrappedFullLen);
        byte[] dek = gcm(Cipher.DECRYPT_MODE, masterKey, dekNonce, aad, wrapped);
        return gcm(Cipher.DECRYPT_MODE, dek, dataNonce, aad, dataCt);
    }

    private static byte[] randomBytes(int n) {
        byte[] b = new byte[n];
        RANDOM.nextBytes(b);
        return b;
    }

    private static byte[] gcm(int mode, byte[] key, byte[] nonce, byte[] aad, byte[] input) {
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(mode, new SecretKeySpec(key, "AES"), new GCMParameterSpec(GCM_TAG_BITS, nonce));
            cipher.updateAAD(aad);
            return cipher.doFinal(input);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("crypto failure", e);
        }
    }
}
