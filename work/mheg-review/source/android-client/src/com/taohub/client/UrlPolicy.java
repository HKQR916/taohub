package com.taohub.client;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

/** HTTP entry points and scoped VLC HLS links. No credentials or file capabilities. */
public final class UrlPolicy {
    private UrlPolicy() {}

    public static URI parse(String input) {
        if (input == null || input.length() > 2048) throw invalid();
        for (int i = 0; i < input.length(); i++) {
            char c = input.charAt(i);
            if (Character.isISOControl(c) || c == '\\') throw invalid();
        }
        String value = input.trim();
        if (value.isEmpty() || value.startsWith("//")) throw invalid();
        if (!value.matches("^[a-zA-Z][a-zA-Z0-9+.-]*://.*")) value = "https://" + value;
        try {
            URI uri = new URI(value);
            String scheme = uri.getScheme().toLowerCase(Locale.ROOT);
            if (!(scheme.equals("http") || scheme.equals("https")) || uri.isOpaque()
                    || uri.getHost() == null || uri.getHost().isEmpty()
                    || uri.getRawUserInfo() != null || uri.getPort() > 65535
                    || uri.getPort() == 0 || uri.getPort() < -1
                    || uri.getRawAuthority().endsWith(":")) throw invalid();
            return uri;
        } catch (URISyntaxException ex) {
            throw invalid();
        }
    }

    public static boolean sameOrigin(URI a, URI b) {
        return a != null && b != null && a.getScheme().equalsIgnoreCase(b.getScheme())
                && a.getHost().equalsIgnoreCase(b.getHost()) && port(a) == port(b);
    }

    /** Narrow outbound VLC capability; never accept arbitrary intent extras or files. */
    public static URI vlcStream(URI entry, String input) {
        URI uri = parse(input);
        if (!sameOrigin(entry, uri) || uri.getRawQuery() != null || uri.getRawFragment() != null
                || !uri.getRawPath().matches("/(?:tvh/[a-f0-9]{32}/)?hls/[a-f0-9]{32}/[a-f0-9]{48}/(?:master|index)\\.m3u8")) throw invalid();
        return uri;
    }

    private static int port(URI uri) {
        return uri.getPort() == -1 ? (uri.getScheme().equalsIgnoreCase("https") ? 443 : 80) : uri.getPort();
    }

    private static IllegalArgumentException invalid() {
        return new IllegalArgumentException("Enter an HTTP or HTTPS address without a username or password.");
    }
}
