package com.taohub.client;

import android.app.Activity;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Non-exported, fixed-path, authenticated two-minute native playback experiment. */
public final class NativeLiveActivity extends Activity {
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final NativeRing ring=new NativeRing(32*1024*1024);
    private volatile boolean closed,jsReady;
    private String origin,id,cookie,decoderStatus="Preparing native decoder…";
    private WebView web;private SurfaceView surface;private FrameLayout stage;private TextView status;
    private volatile NativePlayer player;private volatile HttpURLConnection stream;
    private volatile JSONObject metadata;
    private boolean started,dataOpen,jsPending,workerReady;
    private final ArrayDeque<byte[]> pending=new ArrayDeque<>();private int queued;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        try{URI address=UrlPolicy.parse(getIntent().getStringExtra("origin"));origin=new URI(address.getScheme(),null,address.getHost(),address.getPort(),null,null,null).toString();id=getIntent().getStringExtra("id");if(id==null||!id.matches("[a-f0-9]{32}"))throw new IllegalArgumentException();cookie=android.webkit.CookieManager.getInstance().getCookie(origin);if(cookie==null||cookie.length()>16384)throw new IllegalArgumentException();}
        catch(Exception error){finish();return;}
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(Color.BLACK);setContentView(root);
        LinearLayout tools=new LinearLayout(this);root.addView(tools);
        Button back=new Button(this);back.setText("Stop / Back");back.setOnClickListener(v->finish());tools.addView(back);
        Button data=new Button(this);data.setText("d Data (local)");data.setOnClickListener(v->{dataOpen=!dataOpen;script("TaoNative.data("+dataOpen+")",null);if(!dataOpen)layoutVideo(null);});tools.addView(data);
        status=new TextView(this);status.setTextColor(Color.WHITE);status.setTextSize(12);status.setText("Preparing authenticated native test…");tools.addView(status,new LinearLayout.LayoutParams(0,-2,1));
        FrameLayout viewport=new FrameLayout(this);root.addView(viewport,new LinearLayout.LayoutParams(-1,0,1));
        stage=new FrameLayout(this);viewport.addView(stage,new FrameLayout.LayoutParams(-1,-1));
        viewport.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{int w=r-l,h=b-t;int sw=Math.min(w,h*16/9),sh=sw*9/16;FrameLayout.LayoutParams box=new FrameLayout.LayoutParams(sw,sh,Gravity.CENTER);stage.setLayoutParams(box);});
        surface=new SurfaceView(this);stage.addView(surface,new FrameLayout.LayoutParams(-1,-1));
        web=new WebView(this);web.setBackgroundColor(Color.TRANSPARENT);stage.addView(web,new FrameLayout.LayoutParams(-1,-1));
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(false);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.setWebViewClient(new WebViewClient(){
            public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return r.isForMainFrame();}
            public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){if(r.getUrl().toString().equals("https://taohub-decoder.invalid/native-live.html"))try{return new WebResourceResponse("text/html","UTF-8",getAssets().open("native-live.html"));}catch(IOException ignored){}return new WebResourceResponse("text/plain","UTF-8",403,"Local decoder",Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));}
            public void onReceivedSslError(WebView v,SslErrorHandler h,android.net.http.SslError e){h.cancel();}
            public void onPageFinished(WebView v,String url){if(!closed&&url.equals("https://taohub-decoder.invalid/native-live.html")){jsReady=true;startIfReady();}}
        });
        surface.getHolder().addCallback(new SurfaceHolder.Callback(){public void surfaceCreated(SurfaceHolder h){startIfReady();}public void surfaceChanged(SurfaceHolder h,int f,int w,int z){}public void surfaceDestroyed(SurfaceHolder h){shutdown();}});
        web.loadUrl("https://taohub-decoder.invalid/native-live.html");back.requestFocus();
        handler.postDelayed(()->{if(!closed)failed("The two-minute experiment has finished. Return to normal playback.");},120000);
        new Thread(this::prepare,"taohub-native-source").start();
        handler.postDelayed(tick,100);
    }
    private HttpURLConnection connection(String path)throws IOException{
        HttpURLConnection c=(HttpURLConnection)new URL(origin+path).openConnection();c.setInstanceFollowRedirects(false);c.setConnectTimeout(10000);c.setReadTimeout(10000);c.setRequestProperty("Cookie",cookie);c.setRequestProperty("Accept-Encoding","identity");return c;
    }
    private JSONObject json(String path)throws Exception{
        HttpURLConnection c=connection(path);try{if(c.getResponseCode()!=200)throw new IOException("Server refused native session");ByteArrayOutputStream out=new ByteArrayOutputStream();try(InputStream in=c.getInputStream()){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){if(out.size()+n>131072)throw new IOException("Response too large");out.write(b,0,n);}}return new JSONObject(out.toString("UTF-8"));}finally{c.disconnect();}
    }
    private void prepare(){try{
        long deadline=SystemClock.elapsedRealtime()+20000;
        while(!closed&&SystemClock.elapsedRealtime()<deadline){JSONObject state=json("/api/session/"+id);if(!state.optString("error").isEmpty()&&!state.isNull("error"))throw new IOException("Source rejected");if(state.optBoolean("ready")){metadata=state.getJSONObject("output");handler.post(this::startIfReady);return;}Thread.sleep(300);}
        if(!closed)failed("Native source did not become ready. Check that the server experiment is enabled and the channel uses MPEG-2/AAC.");
    }catch(Exception error){failed("Unable to prepare the native session. Use normal playback or check your administrator account.");}}
    private void startIfReady(){
        if(closed||started||!jsReady||metadata==null||!surface.getHolder().getSurface().isValid())return;started=true;
        script("TaoNative.init("+metadata.toString()+")",value->{if(closed)return;new Thread(this::receive,"taohub-native-stream").start();});
    }
    private void receive(){try{
        JSONObject m=metadata;JSONArray ids=m.getJSONArray("data_pids");int[] data=new int[ids.length()];for(int i=0;i<data.length;i++)data[i]=ids.getInt(i);
        NativeTsFilter filter=new NativeTsFilter(m.getInt("pmt_pid"),m.getInt("pcr_pid"),data);
        stream=connection("/api/native-decode/"+id+"/stream");if(stream.getResponseCode()!=200)throw new IOException("Stream refused");
        player=new NativePlayer(ring,m.getLong("first_audio_pts"),new NativePlayer.Listener(){public void status(String text){handler.post(()->{if(!closed){decoderStatus=text;status.setText(text);}});}public void failed(String text){NativeLiveActivity.this.failed(text);}});
        player.start(surface.getHolder().getSurface());
        try(InputStream input=stream.getInputStream()){byte[] bytes=new byte[32712];int n;while(!closed&&(n=input.read(bytes))!=-1){if(!ring.append(bytes,n))break;byte[] filtered=filter.feed(bytes,n);if(filtered.length>0)synchronized(pending){if(queued+filtered.length>2*1024*1024)throw new IOException("Local decoder fell behind");pending.add(filtered);queued+=filtered.length;}}}
        if(!closed)failed("Native stream ended. Return to TaoHub to reconnect with normal playback.");
    }catch(Exception error){if(!closed)failed("Native transport or local decoder stopped. Normal playback remains available.");}finally{ring.close();if(stream!=null)stream.disconnect();}}
    private final Runnable tick=new Runnable(){public void run(){if(closed)return;
        if(jsReady&&!jsPending){byte[] chunk; synchronized(pending){chunk=workerReady?pending.poll():null;if(chunk!=null)queued-=chunk.length;}double time=player==null?Double.NaN:player.rawTime();
            String call="TaoNative.tick("+(Double.isFinite(time)?Double.toString(time):"null")+","+(chunk==null?"null":JSONObject.quote(android.util.Base64.encodeToString(chunk,android.util.Base64.NO_WRAP)))+")";jsPending=true;
            script(call,value->{jsPending=false;if(closed)return;try{Object decoded=new JSONTokener(value==null?"null":value).nextValue();if(decoded instanceof String){JSONObject result=new JSONObject((String)decoded);workerReady=result.optBoolean("ready");if(player!=null&&workerReady)status.setText(decoderStatus+"\nARIB groups: "+result.optInt("captionCount")+" · BML modules: "+result.optInt("moduleCount")+" · BML loaded: "+result.optBoolean("bmlLoaded"));if(result.has("error")){failed("Local ARIB/BML decoder rejected this stream. Use normal playback.");return;}if(dataOpen&&result.has("videoRect"))layoutVideo(result.optJSONObject("videoRect"));}}catch(JSONException ignored){}});
        }handler.postDelayed(this,50);
    }};
    private void script(String code,ValueCallback<String> callback){if(web!=null&&!closed)web.evaluateJavascript(code,callback);}
    private void layoutVideo(JSONObject rect){
        int width=stage.getWidth(),height=stage.getHeight();if(width<=0||height<=0)return;
        double left=0,top=0,right=1,bottom=1;
        if(rect!=null){left=rect.optDouble("left",Double.NaN);top=rect.optDouble("top",Double.NaN);right=rect.optDouble("right",Double.NaN);bottom=rect.optDouble("bottom",Double.NaN);if(!Double.isFinite(left)||!Double.isFinite(top)||!Double.isFinite(right)||!Double.isFinite(bottom)||left<0||top<0||right>1||bottom>1||right-left<.05||bottom-top<.05)return;}
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams((int)(width*(right-left)),(int)(height*(bottom-top)));p.leftMargin=(int)(width*left);p.topMargin=(int)(height*top);surface.setLayoutParams(p);
    }
    private void failed(String message){handler.post(()->{if(closed)return;status.setText(message);shutdown();});}
    private void shutdown(){if(closed)return;closed=true;handler.removeCallbacks(tick);ring.close();NativePlayer p=player;if(p!=null)p.close();HttpURLConnection s=stream;if(s!=null)new Thread(s::disconnect).start();synchronized(pending){pending.clear();queued=0;}
        if(id!=null&&cookie!=null)new Thread(()->{try{HttpURLConnection c=connection("/api/stop");try{c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");byte[] body=new JSONObject().put("id",id).toString().getBytes(StandardCharsets.UTF_8);c.setFixedLengthStreamingMode(body.length);try(OutputStream out=c.getOutputStream()){out.write(body);}c.getResponseCode();}finally{c.disconnect();}}catch(Exception ignored){}},"taohub-native-stop").start();
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event){if(dataOpen&&event.getAction()==KeyEvent.ACTION_DOWN){int code=event.getKeyCode(),key=code==KeyEvent.KEYCODE_DPAD_UP?1:code==KeyEvent.KEYCODE_DPAD_DOWN?2:code==KeyEvent.KEYCODE_DPAD_LEFT?3:code==KeyEvent.KEYCODE_DPAD_RIGHT?4:code==KeyEvent.KEYCODE_DPAD_CENTER?18:code==KeyEvent.KEYCODE_PROG_BLUE?21:code==KeyEvent.KEYCODE_PROG_RED?22:code==KeyEvent.KEYCODE_PROG_GREEN?23:code==KeyEvent.KEYCODE_PROG_YELLOW?24:0;if(code==KeyEvent.KEYCODE_BACK){dataOpen=false;script("TaoNative.data(false)",null);layoutVideo(null);return true;}if(key>0){script("TaoNative.key("+key+")",null);return true;}}return super.dispatchKeyEvent(event);}
    @Override protected void onPause(){shutdown();super.onPause();}
    @Override protected void onDestroy(){shutdown();if(web!=null){stage.removeView(web);web.destroy();web=null;}super.onDestroy();}
}
