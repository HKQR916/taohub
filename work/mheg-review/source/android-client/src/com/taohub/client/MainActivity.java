package com.taohub.client;

import android.app.Activity;
import android.app.UiModeManager;
import android.content.res.Configuration;
import android.view.KeyEvent;
import java.nio.charset.StandardCharsets;
import java.io.InputStream;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.HttpAuthHandler;
import android.webkit.SslErrorHandler;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.PopupMenu;
import android.widget.ProgressBar;
import android.widget.TextView;
import java.net.URI;

@SuppressWarnings("deprecation")
public final class MainActivity extends Activity {
    private static final int ORANGE = 0xffff9900, BACKGROUND = 0xff101010;
    private SharedPreferences preferences;
    private FrameLayout root, page, fullscreen;
    private LinearLayout normal, toolbar, setup, error;
    private WebView web;
    private ProgressBar progress;
    private URI entry;
    private boolean clearHistory, television;
    private String tvScript;
    private TvController tv;
    private int previousOrientation;
    private WebChromeClient.CustomViewCallback fullscreenCallback;
    private AlertDialog authDialog;
    private HttpAuthHandler pendingAuth;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        UiModeManager mode = (UiModeManager)getSystemService(UI_MODE_SERVICE);
        television = getPackageName().equals("com.taohub.client.tv") || mode.getCurrentModeType() == Configuration.UI_MODE_TYPE_TELEVISION
                || getPackageManager().hasSystemFeature("android.software.leanback");
        if (television) {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
            try (InputStream stream = getAssets().open("tv.js")) {
                tvScript = new String(readAsset(stream), StandardCharsets.UTF_8);
            } catch (java.io.IOException unavailable) { tvScript = null; }
        }
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        preferences = getSharedPreferences("entry", MODE_PRIVATE);
        root = new FrameLayout(this);
        root.setBackgroundColor(BACKGROUND);
        setContentView(root);
        normal = new LinearLayout(this);
        normal.setOrientation(LinearLayout.VERTICAL);
        root.addView(normal, fill());
        toolbar = new LinearLayout(this);
        toolbar.setGravity(Gravity.CENTER_VERTICAL);
        toolbar.setPadding(dp(12), 0, dp(6), 0);
        TextView title = text("TaoHub", 20);
        title.setTextColor(ORANGE);
        toolbar.addView(title, new LinearLayout.LayoutParams(0, dp(48), 1));
        title.setGravity(Gravity.CENTER_VERTICAL);
        Button menu = button("⋮", this::showMenu);
        menu.setContentDescription("TaoHub menu");
        toolbar.addView(menu, new LinearLayout.LayoutParams(dp(56), dp(48)));
        normal.addView(toolbar);
        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100);
        normal.addView(progress, new LinearLayout.LayoutParams(-1, dp(2)));
        page = new FrameLayout(this);
        normal.addView(page, new LinearLayout.LayoutParams(-1, 0, 1));
        configureWebView();
        fullscreen = new FrameLayout(this);
        fullscreen.setBackgroundColor(Color.BLACK);
        fullscreen.setVisibility(View.GONE);
        root.addView(fullscreen, fill());
        if (television) tv = new TvController(this, root, new TvController.Host() {
            @Override public void evaluate(String script, android.webkit.ValueCallback<String> callback) {
                try {
                    if (web != null && UrlPolicy.sameOrigin(entry, UrlPolicy.parse(web.getUrl()))) {
                        web.evaluateJavascript(script, callback); return;
                    }
                } catch (IllegalArgumentException ignored) { }
                callback.onReceiveValue("null");
            }
            @Override public void menu() { showServerMenu(); }
            @Override public void signIn() { if (entry != null && web != null) openTvLogin(); }
            @Override public void nativeLive(String id) {
                if(entry!=null&&id.matches("[a-f0-9]{32}"))startActivity(new Intent(MainActivity.this,NativeLiveActivity.class).putExtra("origin",entry.toString()).putExtra("id",id));
            }
            @Override public void openVlc() {
                if (entry == null || web == null) return;
                try { if (!UrlPolicy.sameOrigin(entry, UrlPolicy.parse(web.getUrl()))) return; }
                catch (IllegalArgumentException invalid) { return; }
                web.evaluateJavascript("typeof vlcUI !== 'undefined' ? vlcUI.handoffUrl() : null", value -> {
                    try {
                        Object decoded = new org.json.JSONTokener(value).nextValue();
                        if (!(decoded instanceof String)) throw new IllegalArgumentException();
                        openVlcStream((String)decoded);
                    } catch (org.json.JSONException | IllegalArgumentException invalid) {
                        showError("Start an HLS channel first. This feature needs the updated TaoHub server.");
                    }
                });
            }
            @Override public void decoderLab() { startActivity(new Intent(MainActivity.this, DecoderLabActivity.class)); }
            @Override public void ready(boolean value) {
                toolbar.setVisibility(value ? View.GONE : View.VISIBLE);
                if (web != null) { web.setFocusable(!value); web.setFocusableInTouchMode(!value); }
            }
            @Override public void active(boolean value) {
                if (value) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }
        });
        // Android 15 edge-to-edge: keep ordinary controls below system bars.
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            if (fullscreenCallback == null) {
                if (Build.VERSION.SDK_INT >= 30) {
                    android.graphics.Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                    normal.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                } else {
                    normal.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                            insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
                }
            }
            return insets;
        });
        String saved = preferences.getString("url", "");
        try { if (!saved.isEmpty()) open(UrlPolicy.parse(saved)); else showSetup(); }
        catch (IllegalArgumentException invalid) { showSetup(); }
    }

    @SuppressWarnings("SetJavaScriptEnabled")
    private void configureWebView() {
        web = new WebView(this);
        web.setBackgroundColor(BACKGROUND);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setUserAgentString(settings.getUserAgentString() + " TaoHubAndroid/0.5.0");
        settings.setSupportMultipleWindows(false);
        if (television) {
            settings.setUseWideViewPort(true);
            settings.setLoadWithOverviewMode(true);
            settings.setUserAgentString(settings.getUserAgentString() + " TaoHubTV/0.5.1");
        }
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        page.addView(web, fill());
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                if (!request.isForMainFrame()) return false;
                if (request.getUrl().toString().startsWith("intent:")) {
                    if (!request.hasGesture()) return true;
                    try {
                        if (!UrlPolicy.sameOrigin(entry, UrlPolicy.parse(view.getUrl()))) return true;
                        Intent parsed = Intent.parseUri(request.getUrl().toString(), Intent.URI_INTENT_SCHEME);
                        if (!"org.videolan.vlc".equals(parsed.getPackage())) return true;
                        openVlcStream(parsed.getDataString());
                    } catch (java.net.URISyntaxException | IllegalArgumentException invalid) {
                        showError("This VLC link is not a current TaoHub HLS stream.");
                    }
                    return true;
                }
                try {
                    URI target = UrlPolicy.parse(request.getUrl().toString());
                    if (UrlPolicy.sameOrigin(entry, target)) return false;
                    // Cross-origin navigation never inherits native credentials or headers.
                    if (request.hasGesture()) openBrowser(target);
                    else showError("This page redirected to another server. Change the saved address to continue.");
                } catch (IllegalArgumentException invalid) {
                    showError("This link cannot be opened in TaoHub.");
                }
                return true;
            }
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                progress.setVisibility(View.VISIBLE);
                if (tv != null) tv.reset();
                if (error != null) error.setVisibility(View.GONE);
            }
            @Override public void onPageFinished(WebView view, String url) {
                progress.setVisibility(View.INVISIBLE);
                if (clearHistory) { view.clearHistory(); clearHistory = false; }
                CookieManager.getInstance().flush();
                // Inject only the packaged UI adapter, only into the configured origin.
                if (tv != null) tv.resume();
                if (television && tvScript != null) {
                    try { if (UrlPolicy.sameOrigin(entry, UrlPolicy.parse(url))) view.evaluateJavascript(tvScript, null); }
                    catch (IllegalArgumentException ignored) { }
                }
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError failure) {
                if (request.isForMainFrame()) showError("Cannot reach TaoHub. Check the address, network and server.");
            }
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                if (request.isForMainFrame() && response.getStatusCode() >= 400 && response.getStatusCode() != 401)
                    showError("The server returned HTTP " + response.getStatusCode() + ".");
            }
            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError failure) {
                handler.cancel();
                showError("The server certificate could not be verified. Fix its HTTPS certificate or change the address.");
            }
            @Override public void onReceivedHttpAuthRequest(WebView view, HttpAuthHandler handler, String host, String realm) {
                showHttpAuth(handler, host);
            }
            @Override public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {
                // A crashed WebView cannot be reused. Restarting the activity recreates it.
                page.removeView(web);
                web.destroy(); web = null;
                showError("Android WebView stopped. Reopen TaoHub to reconnect.");
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onProgressChanged(WebView view, int value) { progress.setProgress(value); }
            @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                if (fullscreenCallback != null) { callback.onCustomViewHidden(); return; }
                previousOrientation = getRequestedOrientation();
                fullscreenCallback = callback;
                fullscreen.addView(view, fill());
                fullscreen.setVisibility(View.VISIBLE);
                normal.setVisibility(View.GONE);
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
                setFullscreenBars(true);
            }
            @Override public void onHideCustomView() { leaveFullscreen(); }
        });
        web.setDownloadListener((url, userAgent, disposition, mime, size) -> {
            try {
                URI target = UrlPolicy.parse(url);
                if (!UrlPolicy.sameOrigin(entry, target)) return;
                new AlertDialog.Builder(this).setTitle("Download in browser")
                        .setMessage("Your browser handles downloads. You may need to sign in there separately.")
                        .setPositiveButton("Open browser", (dialog, which) -> openBrowser(target))
                        .setNegativeButton("Cancel", null).show();
            } catch (IllegalArgumentException invalid) { showError("This download address is unavailable."); }
        });
    }

    private void showSetup() {
        if (tv != null) { tv.pause(); tv.reset(); }
        leaveFullscreen();
        entry = null;
        dismissAuth();
        if (web != null) { web.stopLoading(); web.loadUrl("about:blank"); web.setVisibility(View.GONE); }
        if (error != null) error.setVisibility(View.GONE);
        if (setup != null) page.removeView(setup);
        setup = new LinearLayout(this);
        setup.setOrientation(LinearLayout.VERTICAL);
        setup.setGravity(Gravity.CENTER_VERTICAL);
        setup.setPadding(dp(24), dp(16), dp(24), dp(16));
        setup.setBackgroundColor(BACKGROUND);
        TextView heading = text("Connect to your TaoHub", 24);
        setup.addView(heading);
        TextView hint = text("Enter the TaoHub website address, not the Tvheadend address. It stays saved on this device.", 16);
        hint.setPadding(0, dp(16), 0, dp(12)); setup.addView(hint);
        EditText address = new EditText(this);
        address.setSingleLine(true);
        address.setTextColor(Color.WHITE);
        address.setHintTextColor(0xffaaaaaa);
        address.setHint("https://tv.example.com");
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        address.setText(preferences.getString("url", ""));
        address.setSelectAllOnFocus(true);
        address.setContentDescription("TaoHub website address");
        setup.addView(address, new LinearLayout.LayoutParams(-1, dp(56)));
        setup.addView(button("Save and open", v -> {
            try {
                URI chosen = UrlPolicy.parse(address.getText().toString());
                preferences.edit().putString("url", chosen.toString()).apply();
                ((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(address.getWindowToken(), 0);
                open(chosen);
            } catch (IllegalArgumentException invalid) { address.setError(invalid.getMessage()); }
        }));
        TextView note = text("HTTPS is recommended. For a local HTTP server, include http:// explicitly.", 14);
        note.setPadding(0, dp(12), 0, 0); setup.addView(note);
        page.addView(setup, fill());
    }

    private void open(URI chosen) {
        if (web == null) configureWebView();
        entry = chosen;
        dismissAuth();
        if (setup != null) { page.removeView(setup); setup = null; }
        if (error != null) error.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        clearHistory = true;
        web.loadUrl(chosen.toString());
    }

    private void showMenu(View anchor) {
        PopupMenu menu = new PopupMenu(this, anchor);
        menu.getMenu().add(0, 1, 0, "Change server address");
        menu.getMenu().add(0, 2, 1, "Reload");
        menu.getMenu().add(0, 3, 2, "Open in browser");
        if (television) menu.getMenu().add(0, 4, 3, "On-device decoder test");
        menu.setOnMenuItemClickListener(item -> {
            if (item.getItemId() == 1) showSetup();
            else if (item.getItemId() == 2) retry();
            else if (item.getItemId() == 4) startActivity(new Intent(this, DecoderLabActivity.class));
            else if (entry != null) openBrowser(entry);
            return true;
        });
        menu.show();
    }

    private void showError(String message) {
        if (tv != null) { tv.pause(); tv.reset(); }
        if (entry == null) return;
        leaveFullscreen();
        if (error != null) page.removeView(error);
        error = new LinearLayout(this);
        error.setOrientation(LinearLayout.VERTICAL);
        error.setGravity(Gravity.CENTER);
        error.setPadding(dp(24), dp(24), dp(24), dp(24));
        error.setBackgroundColor(BACKGROUND);
        TextView status = text(message, 18);
        status.setGravity(Gravity.CENTER); error.addView(status);
        error.addView(button("Retry", v -> retry()));
        error.addView(button("Change address", v -> showSetup()));
        page.addView(error, fill());
        progress.setVisibility(View.INVISIBLE);
    }

    private void retry() {
        if (entry != null) open(entry); else showSetup();
    }

    private void showHttpAuth(HttpAuthHandler handler, String host) {
        if (entry == null || !entry.getHost().equalsIgnoreCase(host)) { handler.cancel(); return; }
        dismissAuth();
        pendingAuth = handler;
        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(LinearLayout.VERTICAL); fields.setPadding(dp(24), dp(8), dp(24), 0);
        EditText username = new EditText(this), password = new EditText(this);
        username.setHint("Username"); username.setSingleLine(true);
        username.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_NORMAL);
        password.setHint("Password"); password.setSingleLine(true);
        password.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        if (Build.VERSION.SDK_INT >= 26) fields.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        fields.addView(username); fields.addView(password);
        authDialog = new AlertDialog.Builder(this).setTitle("Server authentication")
                .setMessage(entry.getScheme() + "://" + entry.getRawAuthority()).setView(fields)
                .setPositiveButton("Sign in", (dialog, which) -> {
                    pendingAuth = null; authDialog = null;
                    handler.proceed(username.getText().toString(), password.getText().toString());
                })
                .setNegativeButton("Cancel", (dialog, which) -> { pendingAuth = null; authDialog = null; handler.cancel(); })
                .setOnCancelListener(dialog -> { pendingAuth = null; authDialog = null; handler.cancel(); }).create();
        authDialog.show();
    }

    private void dismissAuth() {
        if (pendingAuth != null) { pendingAuth.cancel(); pendingAuth = null; }
        if (authDialog != null) { authDialog.dismiss(); authDialog = null; }
    }

    private void openVlcStream(String input) {
        if (web == null || !UrlPolicy.sameOrigin(entry, UrlPolicy.parse(web.getUrl()))) throw new IllegalArgumentException();
        URI target = UrlPolicy.vlcStream(entry, input);
        Intent intent = new Intent(Intent.ACTION_VIEW);
        intent.setDataAndType(Uri.parse(target.toString()), "application/vnd.apple.mpegurl");
        intent.setPackage("org.videolan.vlc");
        try { startActivity(intent); }
        catch (android.content.ActivityNotFoundException unavailable) {
            showError("Install VLC on this device first. Reconnect to resume TaoHub playback.");
        }
    }

    private void openBrowser(URI target) {
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(target.toString())).addCategory(Intent.CATEGORY_BROWSABLE)); }
        catch (android.content.ActivityNotFoundException unavailable) {
            new AlertDialog.Builder(this).setMessage("No browser is installed.").setPositiveButton("OK", null).show();
        }
    }

    private void leaveFullscreen() {
        if (fullscreenCallback == null) return;
        WebChromeClient.CustomViewCallback callback = fullscreenCallback;
        fullscreenCallback = null;
        fullscreen.removeAllViews(); fullscreen.setVisibility(View.GONE);
        normal.setVisibility(View.VISIBLE);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setRequestedOrientation(previousOrientation);
        setFullscreenBars(false);
        callback.onCustomViewHidden();
        root.requestApplyInsets();
    }

    @SuppressWarnings("deprecation")
    private void setFullscreenBars(boolean enabled) {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                if (enabled) {
                    controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                    controller.hide(WindowInsets.Type.systemBars());
                } else controller.show(WindowInsets.Type.systemBars());
            }
        } else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | (enabled ?
                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY : 0));
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && fullscreenCallback != null) setFullscreenBars(true);
    }
    private static byte[] readAsset(InputStream stream) throws java.io.IOException {
        java.io.ByteArrayOutputStream output = new java.io.ByteArrayOutputStream();
        byte[] buffer = new byte[4096]; int count;
        while ((count = stream.read(buffer)) != -1) output.write(buffer, 0, count);
        return output.toByteArray();
    }
    private void openTvLogin() {
        if (entry == null || web == null) return;
        try {
            if (UrlPolicy.sameOrigin(entry, UrlPolicy.parse(web.getUrl()))) {
                web.evaluateJavascript("window.TaoTV && window.TaoTV.command('sign-in')", result -> {
                    if (!"true".equals(result) && entry != null && web != null) web.loadUrl(entry.resolve("/login").toString());
                });
            }
        } catch (IllegalArgumentException ignored) { }
    }
    private void showServerMenu() {
        new AlertDialog.Builder(this).setTitle("TaoHub TV · Connection")
                .setItems(new String[]{"Change server address", "Reload", "Sign in / switch account"}, (dialog, which) -> {
                    if (which == 0) showSetup();
                    else if (which == 1) retry();
                    else if (entry != null && web != null) openTvLogin();
                }).setNegativeButton("Back", null).show();
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (tv != null && tv.handleKey(event)) return true;
        if (television && authDialog == null && event.getKeyCode() == KeyEvent.KEYCODE_MENU) {
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) showServerMenu();
            return true;
        }
        return super.dispatchKeyEvent(event);
    }
    @Override public void onBackPressed() {
        if (tv != null && tv.back()) return;
        nativeBack();
    }
    private void nativeBack() {
        if (fullscreenCallback != null) leaveFullscreen();
        else if (setup != null && !preferences.getString("url", "").isEmpty()) open(UrlPolicy.parse(preferences.getString("url", "")));
        else if (web != null && web.canGoBack() && entry != null) web.goBack();
        else super.onBackPressed();
    }
    @Override protected void onPause() {
        if (tv != null) tv.pause();
        if (web != null) web.onPause();
        CookieManager.getInstance().flush();
        super.onPause();
    }
    @Override protected void onResume() { super.onResume(); if (web != null) web.onResume(); if (tv != null) tv.resume(); }
    @Override protected void onDestroy() {
        if (tv != null) tv.destroy();
        dismissAuth(); leaveFullscreen();
        if (web != null) { page.removeView(web); web.destroy(); web = null; }
        super.onDestroy();
    }
    private FrameLayout.LayoutParams fill() { return new FrameLayout.LayoutParams(-1, -1); }
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private TextView text(String value, int size) {
        TextView label = new TextView(this); label.setText(value); label.setTextSize(size); label.setTextColor(Color.WHITE); return label;
    }
    private Button button(String title, View.OnClickListener action) {
        Button button = new Button(this); button.setText(title); button.setAllCaps(false);
        button.setMinHeight(dp(48)); button.setOnClickListener(action); return button;
    }
}
