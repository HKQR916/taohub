package com.taohub.client;

import java.net.URI;

public final class UrlPolicyTest {
    private static int assertions;
    private static void check(boolean value) {
        assertions++;
        if (!value) throw new AssertionError("URL policy assertion " + assertions);
    }
    private static void reject(String input) {
        try { UrlPolicy.parse(input); throw new AssertionError("Accepted unsafe or malformed URL"); }
        catch (IllegalArgumentException expected) { assertions++; }
    }
    public static void main(String[] args) {
        check(UrlPolicy.parse("tv.example.com").toString().equals("https://tv.example.com"));
        check(UrlPolicy.parse(" tv.example.com:8787/#/watch/test ").getPort() == 8787);
        check(UrlPolicy.parse("http://192.0.2.4:8787/").getScheme().equals("http"));
        check(UrlPolicy.parse("http://[2001:db8::1]:8787/").getPort() == 8787);
        URI root = UrlPolicy.parse("https://tv.example.com/app/#/home");
        check(UrlPolicy.sameOrigin(root, UrlPolicy.parse("HTTPS://TV.EXAMPLE.COM:443/app/#/watch/1")));
        check(!UrlPolicy.sameOrigin(root, UrlPolicy.parse("http://tv.example.com/")));
        check(!UrlPolicy.sameOrigin(root, UrlPolicy.parse("https://tv.example.com:8443/")));
        check(!UrlPolicy.sameOrigin(root, UrlPolicy.parse("https://tv.example.com.evil.example/")));
        check(!UrlPolicy.sameOrigin(root, UrlPolicy.parse("https://evil.example/tv.example.com")));
        check(!UrlPolicy.sameOrigin(root, null));
        for (String value : new String[] {null, "", " ", "//evil.example", "file:///etc/passwd", "content://media/file",
                "javascript:alert(1)", "data:text/html,test", "intent://test", "ftp://tv.example.com",
                "https://user:password@tv.example.com/", "https://tv.example.com@evil.example/",
                "https://tv.example.com:0/", "https://tv.example.com:65536/", "https://tv.example.com:-1/",
                "https://tv.example.com:/", "https://", "https://tv.example.com\\@evil.example",
                "https://tv.example.com/\nheader", "https://tv.example.com/\t", "https://tv.example.com/%zz",
                "https://bad host.example/", new String(new char[2049]).replace('\0', 'a')}) reject(value);
        String media = "https://tv.example.com/hls/" + "a".repeat(32) + "/" + "b".repeat(48) + "/master.m3u8";
        check(UrlPolicy.vlcStream(root, media).toString().equals(media));
        for (String invalid : new String[]{media.replace("tv.example.com", "evil.example"), media+"?option=test", media+"#option", media.replace("master.m3u8", "../file"), media.replace("b".repeat(48)+"/", "")}) {
            try { UrlPolicy.vlcStream(root, invalid); throw new AssertionError("Accepted unsafe VLC link"); }
            catch (IllegalArgumentException expected) { assertions++; }
        }
        System.out.println("URL policy: " + assertions + " assertions passed");
    }
}
