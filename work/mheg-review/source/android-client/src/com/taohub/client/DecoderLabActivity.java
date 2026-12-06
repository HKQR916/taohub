package com.taohub.client;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.ActivityInfo;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.os.Build;
import android.os.Bundle;
import android.graphics.Color;
import android.view.ViewGroup;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** Offline, non-exported synthetic decoder experiment. Never accepts a stream URL. */
public final class DecoderLabActivity extends Activity {
    private WebView web;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(18,8,18,8);root.setBackgroundColor(0xff101722);setContentView(root);
        LinearLayout buttons=new LinearLayout(this);root.addView(buttons);
        Button back=new Button(this);back.setText("Back to TaoHub");back.setOnClickListener(v->finish());buttons.addView(back);
        Button rerun=new Button(this);rerun.setText("Run again");rerun.setOnClickListener(v->web.reload());buttons.addView(rerun);
        Button licenses=new Button(this);licenses.setText("Licenses");licenses.setOnClickListener(v->new AlertDialog.Builder(this).setTitle("Decoder lab licenses").setMessage(asset("decoder-lab-NOTICES.txt")).setPositiveButton("Back",null).show());buttons.addView(licenses);
        TextView codecs=new TextView(this);codecs.setTextColor(Color.WHITE);codecs.setTextSize(14);codecs.setText(codecs());
        ScrollView scroll=new ScrollView(this);scroll.setFocusable(true);scroll.addView(codecs);root.addView(scroll,new LinearLayout.LayoutParams(-1,(int)(100*getResources().getDisplayMetrics().density)));
        web=new WebView(this);root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        WebSettings settings=web.getSettings();settings.setJavaScriptEnabled(true);settings.setCacheMode(WebSettings.LOAD_NO_CACHE);settings.setDomStorageEnabled(false);settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest request){return request.isForMainFrame();}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest request){
                // This reserved origin is served only from the APK. Every other
                // request is answered locally; none is sent to a host or upstream.
                if(request.getUrl().toString().equals("https://taohub-decoder.invalid/decoder-lab.html"))try{
                    return new WebResourceResponse("text/html","UTF-8",getAssets().open("decoder-lab.html"));
                }catch(IOException ignored){}
                return new WebResourceResponse("text/plain","UTF-8",403,"Offline lab",java.util.Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onReceivedSslError(WebView v,SslErrorHandler handler,android.net.http.SslError error){handler.cancel();}
        });
        web.loadUrl("https://taohub-decoder.invalid/decoder-lab.html");back.requestFocus();
    }
    private String asset(String name){try(InputStream stream=getAssets().open(name)){
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] b=new byte[4096];int n;while((n=stream.read(b))!=-1)bytes.write(b,0,n);return bytes.toString(StandardCharsets.UTF_8.name());
    }catch(IOException error){return "Packaged resource unavailable.";}}
    private String codecs(){
        StringBuilder result=new StringBuilder("Platform decoder inventory (reported capability, not a playback benchmark)\n");
        try{for(MediaCodecInfo codec:new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()){
            if(codec.isEncoder())continue;
            for(String type:codec.getSupportedTypes())if(type.equals("video/mpeg2")||type.equals("video/avc")||type.equals("video/hevc")){
                result.append(type).append(" · ").append(codec.getName());
                if(Build.VERSION.SDK_INT>=29)result.append(" · hardware=").append(codec.isHardwareAccelerated());else result.append(" · hardware flag unavailable on this Android version");
                result.append('\n');
            }
        }}catch(RuntimeException error){result.append("Decoder inventory unavailable\n");}
        return result.toString();
    }
    @Override protected void onPause(){web.onPause();super.onPause();}
    @Override protected void onResume(){super.onResume();if(web!=null)web.onResume();}
    @Override protected void onDestroy(){if(web!=null){((ViewGroup)web.getParent()).removeView(web);web.destroy();web=null;}super.onDestroy();}
}
