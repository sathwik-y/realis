package dev.vic.user;

/** Maps a pasted LLM API key to its provider by prefix and supplies a default model. Mirrors the
 *  engine's {@code detect_provider} so the control plane and compute plane agree. */
public final class LlmProviders {

    private LlmProviders() {}

    /** Provider for a key, or "" if the prefix is unrecognized. Order matters: sk-ant- before sk-. */
    public static String detect(String key) {
        String k = key.strip();
        if (k.startsWith("sk-ant-")) {
            return "anthropic";
        }
        if (k.startsWith("AIza") || k.startsWith("AQ.")) {
            return "gemini";
        }
        if (k.startsWith("sk-")) {
            return "openai";
        }
        return "";
    }

    public static String defaultModel(String provider) {
        return switch (provider) {
            case "anthropic" -> "claude-opus-4-8";
            case "openai" -> "gpt-5.5";
            case "gemini" -> "gemini-2.5-flash";
            default -> throw new IllegalArgumentException("unknown provider: " + provider);
        };
    }

    /** Non-secret masked preview, e.g. {@code AIza…mB0I}. */
    public static String mask(String key) {
        String k = key.strip();
        if (k.length() <= 8) {
            return "••••";
        }
        return k.substring(0, 4) + "…" + k.substring(k.length() - 4);
    }
}
