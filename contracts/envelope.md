# Credential envelope format (v1)

Sandbox credentials are encrypted with **envelope encryption**: a random per-credential data
key (DEK) encrypts the plaintext; the master key (or KMS) wraps the DEK. Both planes implement
this identically — Java encrypts on write (`POST /vendors/{id}/credentials`), Python decrypts
in-memory at probe time. The wire format below is the contract; it must match byte-for-byte.

## Blob layout (stored in `sandbox_credentials.encrypted_payload BYTEA`)

```
+--------+---------+--------+------------------+--------------+------------+-------------------------+
| MAGIC  | version | scheme | wrapped_dek_len  | wrapped_dek  | data_nonce | data_ciphertext(+tag)   |
| 2 B    | 1 B     | 1 B    | 2 B (uint16 BE)  | N B          | 12 B       | variable                |
+--------+---------+--------+------------------+--------------+------------+-------------------------+
```

- `MAGIC` = ASCII `"VC"` (0x56 0x43).
- `version` = 0x01.
- `scheme`:
  - `0x01` **local** — `wrapped_dek = dek_nonce(12 B) || AES-256-GCM(master_key).encrypt(dek_nonce, DEK, aad=user_id)`; so `wrapped_dek_len = 60` (12 nonce + 32 DEK + 16 tag).
  - `0x02` **kms** — `wrapped_dek = KMS.Encrypt(DEK)` ciphertext blob (variable length); `kms_key_id` column holds the key ARN.
- `data_ciphertext = AES-256-GCM(DEK).encrypt(data_nonce, plaintext, aad=user_id)`.

## Rules

- DEK is **32 random bytes**, fresh per encryption.
- `master_key` = base64-decoded `MASTER_KEY` env (exactly 32 bytes).
- AAD (additional authenticated data) for **both** GCM operations = the user's UUID as UTF-8
  bytes of its canonical string form. This binds ciphertext to its owner (no swapping).
- `kms_key_id` column records the scheme: `"local-v1"` or the KMS key ARN.
- Nothing here is ever logged, returned by the API, or shown in the UI.

## Reference (local scheme)

Encrypt(user_id, plaintext):
1. `DEK = random(32)`
2. `data_nonce = random(12)`; `data_ct = AESGCM(DEK).encrypt(data_nonce, plaintext, user_id)`
3. `dek_nonce = random(12)`; `wrapped = AESGCM(master_key).encrypt(dek_nonce, DEK, user_id)`
4. `blob = "VC" + 0x01 + 0x01 + uint16be(12+len(wrapped)) + dek_nonce + wrapped + data_nonce + data_ct`

Decrypt(user_id, blob): parse header → `DEK = AESGCM(master_key).decrypt(dek_nonce, wrapped, user_id)`
→ `plaintext = AESGCM(DEK).decrypt(data_nonce, data_ct, user_id)`.
