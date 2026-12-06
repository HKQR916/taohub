package com.taohub.client;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.InputType;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.ValueCallback;
import android.widget.*;
import org.json.*;
import java.util.*;

/** Native TV browse, login and control surfaces over the existing protected player. */
public final class TvController {
    public interface Host {
        void evaluate(String script, ValueCallback<String> callback);
        void menu();
        void signIn();
        void ready(boolean value);
        void decoderLab();
        void nativeLive(String id);
        void openVlc();
        void active(boolean value);
    }
    private static final int WHITE=0xfff5f5f7, MUTED=0xffb5bac5, ORANGE=0xffff9900;
    private final Activity activity;
    private final Host host;
    private final FrameLayout overlay;
    private final LinearLayout drawer, bar, loginPanel, info, dataHint;
    private final ListView list;
    private final TextView heading, empty, nowTitle, nowMeta, status, browseMessage, dataStatus;
    private final Button liveTab, favTab, dvrTab, pause;
    private final EditText username, password;
    private final CheckBox remember;
    private final Button loginButton;
    private final TextView loginStatus;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final TvState state=new TvState();
    private final ArrayList<JSONObject> visible=new ArrayList<>();
    private JSONObject snapshot=new JSONObject();
    private String tag="", tagName="All tags";
    private String category="live", query="", signature="", mode="", loginMessage="";
    private boolean ready, running, waiting, disposed, dialogOpen, exiting, labPending;
    private int epoch;
    private AlertDialog dialog, consentDialog;
    private int consentToken;
    private Boolean previewLayout;
    private final Runnable poll=this::poll;
    private final ArrayAdapter<String> adapter;

    public TvController(Activity activity, FrameLayout root, Host host) {
        this.activity=activity;this.host=host;
        overlay=new FrameLayout(activity);overlay.setFocusable(true);overlay.setId(View.generateViewId());
        overlay.setVisibility(View.GONE);root.addView(overlay,new FrameLayout.LayoutParams(-1,-1));
        drawer=column();drawer.setPadding(dp(22),dp(20),dp(22),dp(16));drawer.setBackground(background(0xf5161b25,18));
        int width=Math.min(dp(440),(int)(activity.getResources().getDisplayMetrics().widthPixels*.49));
        FrameLayout.LayoutParams panel=new FrameLayout.LayoutParams(width,-1,Gravity.LEFT);panel.setMargins(dp(20),dp(20),0,dp(20));overlay.addView(drawer,panel);
        TextView brand=text("TaoHub",30,WHITE);brand.setTypeface(null,Typeface.BOLD);drawer.addView(brand);
        drawer.addView(text("TELEVISION",12,ORANGE));
        LinearLayout tabs=row();drawer.addView(tabs);
        liveTab=tab(tabs,"Live",()->category("live"));favTab=tab(tabs,"Favourites",()->category("fav"));dvrTab=tab(tabs,"Recordings",()->category("dvr"));
        LinearLayout tools=row();drawer.addView(tools);tab(tools,"Tags",this::tags);tab(tools,"Search",this::search);tab(tools,"Settings",this::settings);
        heading=text("Live channels",16,MUTED);heading.setPadding(0,dp(12),0,dp(8));drawer.addView(heading);
        browseMessage=text("",14,MUTED);browseMessage.setMaxLines(2);drawer.addView(browseMessage);
        list=new ListView(activity);list.setId(View.generateViewId());list.setDividerHeight(dp(4));list.setChoiceMode(ListView.CHOICE_MODE_SINGLE);list.setSelector(selector());list.setFocusable(true);
        adapter=new ArrayAdapter<String>(activity,android.R.layout.simple_list_item_1,new ArrayList<>()){
            @Override public View getView(int position,View convert,ViewGroup parent){
                TextView view=(TextView)super.getView(position,convert,parent);view.setTextColor(WHITE);view.setTextSize(18);view.setMinHeight(dp(62));view.setMaxLines(2);view.setPadding(dp(14),dp(8),dp(12),dp(8));view.setGravity(Gravity.CENTER_VERTICAL);return view;
            }
        };
        list.setAdapter(adapter);drawer.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        empty=text("Connecting to TaoHub…",18,MUTED);list.setEmptyView(empty);drawer.addView(empty);
        list.setOnItemClickListener((parent,view,position,id)->tune(position));
        list.setOnKeyListener((view,key,event)->{
            if(event.getAction()!=KeyEvent.ACTION_DOWN)return false;
            if(key==KeyEvent.KEYCODE_DPAD_RIGHT){showControls();return true;}
            if(key==KeyEvent.KEYCODE_DPAD_LEFT||(key==KeyEvent.KEYCODE_DPAD_UP&&list.getSelectedItemPosition()<=0)){liveTab.requestFocus();return true;}
            return false;
        });
        for(Button tab:new Button[]{liveTab,favTab,dvrTab})tab.setNextFocusDownId(list.getId());
        drawer.addView(text("↑↓ Browse   OK Watch   → Controls   Back Exit",12,MUTED));
        info=column();info.setPadding(dp(32),dp(14),dp(32),dp(12));info.setBackground(background(0xe610141d,0));
        nowTitle=text("TaoHub",23,WHITE);nowTitle.setTypeface(null,Typeface.BOLD);nowTitle.setMaxLines(2);nowMeta=text("",16,MUTED);nowMeta.setMaxLines(2);status=text("",15,ORANGE);status.setMaxLines(2);
        info.addView(nowTitle);info.addView(nowMeta);info.addView(status);
        FrameLayout.LayoutParams infoPos=new FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM);infoPos.bottomMargin=dp(82);overlay.addView(info,infoPos);
        HorizontalScrollView strip=new HorizontalScrollView(activity);strip.setFillViewport(true);strip.setHorizontalScrollBarEnabled(false);
        bar=row();bar.setPadding(dp(24),dp(10),dp(24),dp(12));bar.setBackgroundColor(0xf510141d);strip.addView(bar,new ViewGroup.LayoutParams(-1,-2));
        FrameLayout.LayoutParams barPos=new FrameLayout.LayoutParams(-1,dp(80),Gravity.BOTTOM);overlay.addView(strip,barPos);
        action("Channels",this::browse);pause=action("Pause",()->{command("play",null);showControls();});action("Subtitles",()->chooseSetting("subtitle"));action("Quality",this::quality);action("d Data",this::dataMenu);action("More",this::more);
        dataHint=column();dataHint.setPadding(dp(24),dp(12),dp(24),dp(12));dataHint.setBackground(background(0xdd10141d,8));
        dataHint.addView(text("d Data · Receiver remote",18,ORANGE));dataHint.addView(text("Arrows / OK: broadcaster   Back: TV controls",14,WHITE));
        dataStatus=text("",13,MUTED);dataStatus.setMaxLines(2);dataHint.addView(dataStatus);
        FrameLayout.LayoutParams dataPos=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.RIGHT);dataPos.setMargins(0,dp(18),dp(24),0);overlay.addView(dataHint,dataPos);
        loginPanel=column();loginPanel.setPadding(dp(36),dp(24),dp(36),dp(24));loginPanel.setBackground(background(0xff161b25,16));
        loginPanel.addView(text("TaoHub · Sign in",28,ORANGE));username=field("Username",false);password=field("Password",true);loginPanel.addView(username);loginPanel.addView(password);
        remember=new CheckBox(activity);remember.setText("Save sign-in · 30 days");remember.setTextColor(WHITE);loginPanel.addView(remember);
        loginStatus=text("",16,ORANGE);loginPanel.addView(loginStatus);loginButton=button("Sign in",this::submitLogin);loginPanel.addView(loginButton);loginPanel.addView(button("Server address / Reload",host::menu));
        FrameLayout.LayoutParams loginPos=new FrameLayout.LayoutParams(Math.min(dp(480),activity.getResources().getDisplayMetrics().widthPixels-dp(80)),-2,Gravity.CENTER);overlay.addView(loginPanel,loginPos);
        overlay.setOnTouchListener((v,event)->{if(ready&&state.mode==TvState.Mode.PLAYBACK){showControls();return true;}if(ready&&state.mode==TvState.Mode.BROWSE&&state.active){state.mode=TvState.Mode.PLAYBACK;render();return true;}return false;});
        render();
    }
    private void submitLogin(){
        if(username.getText().toString().trim().isEmpty()){username.setError("Enter your username");username.requestFocus();return;}
        if(password.getText().length()==0){password.setError("Enter your password");password.requestFocus();return;}
        try{JSONObject arg=new JSONObject().put("username",username.getText().toString()).put("password",password.getText().toString()).put("remember",remember.isChecked());command("login",arg);password.setText("");loginButton.setEnabled(false);}
        catch(JSONException ignored){}
    }
    private int dp(int x){return Math.round(x*activity.getResources().getDisplayMetrics().density);}
    private LinearLayout column(){LinearLayout v=new LinearLayout(activity);v.setOrientation(LinearLayout.VERTICAL);return v;}
    private LinearLayout row(){LinearLayout v=new LinearLayout(activity);v.setOrientation(LinearLayout.HORIZONTAL);return v;}
    private TextView text(String value,int size,int colour){TextView v=new TextView(activity);v.setText(value);v.setTextSize(size);v.setTextColor(colour);return v;}
    private GradientDrawable background(int colour,int radius){GradientDrawable d=new GradientDrawable();d.setColor(colour);d.setCornerRadius(dp(radius));return d;}
    private StateListDrawable selector(){StateListDrawable d=new StateListDrawable();GradientDrawable focus=background(0xff66451c,8);focus.setStroke(dp(2),ORANGE);d.addState(new int[]{android.R.attr.state_focused},focus);d.addState(new int[]{android.R.attr.state_pressed},focus);d.addState(new int[]{android.R.attr.state_selected},focus);d.addState(new int[]{},background(0xff242b38,8));return d;}
    private Button button(String label,Runnable action){Button b=new Button(activity);b.setId(View.generateViewId());b.setAllCaps(false);b.setText(label);b.setTextSize(16);b.setTextColor(WHITE);b.setMinHeight(dp(48));b.setPadding(dp(12),dp(4),dp(12),dp(4));b.setBackground(selector());b.setOnClickListener(v->{state.touch(SystemClock.elapsedRealtime());action.run();});return b;}
    private Button tab(LinearLayout row,String label,Runnable action){Button b=button(label,action);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(48),1);p.setMargins(dp(2),dp(6),dp(2),0);row.addView(b,p);return b;}
    private Button action(String label,Runnable action){Button b=button(label,action);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(dp(130),dp(54));p.setMargins(dp(4),0,dp(4),0);bar.addView(b,p);return b;}
    private EditText field(String hint,boolean secret){EditText e=new EditText(activity);e.setHint(hint);e.setHintTextColor(MUTED);e.setTextColor(WHITE);e.setTextSize(20);e.setSingleLine(true);e.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(secret?256:64)});e.setInputType(InputType.TYPE_CLASS_TEXT|(secret?InputType.TYPE_TEXT_VARIATION_PASSWORD:InputType.TYPE_TEXT_VARIATION_NORMAL));e.setMinHeight(dp(56));return e;}
    public void resume(){running=true;handler.removeCallbacks(poll);handler.post(poll);}
    public void pause(){running=false;handler.removeCallbacks(poll);}
    public void destroy(){disposed=true;pause();if(dialog!=null)dialog.dismiss();if(consentDialog!=null)consentDialog.dismiss();}
    public void reset(){epoch++;waiting=false;ready=false;previewLayout=null;labPending=false;mode="";signature="";state.stopped();overlay.setVisibility(View.GONE);if(dialog!=null)dialog.dismiss();if(consentDialog!=null)consentDialog.dismiss();consentDialog=null;consentToken=0;host.ready(false);host.active(false);}
    private void poll(){
        if(disposed||!running)return;
        TvState.Mode before=state.mode;state.tick(SystemClock.elapsedRealtime());if(before!=state.mode)render();
        if(!waiting){waiting=true;final int generation=epoch;
            host.evaluate("window.TaoTV ? JSON.stringify(window.TaoTV.snapshot()) : null",value->{
                if(disposed||generation!=epoch)return;waiting=false;
                try{Object decoded=new JSONTokener(value==null?"null":value).nextValue();if(decoded instanceof String&&((String)decoded).length()<=6000000)update(new JSONObject((String)decoded));}
                catch(JSONException ignored){}
            });
        }
        handler.postDelayed(poll,1000);
    }
    private void update(JSONObject data){
        if(data.optInt("version")!=3)return;
        if(exiting&&data.optBoolean("released")){activity.finish();return;}
        String next=data.optString("mode");if(!next.equals("tv")&&!next.equals("login"))return;
        boolean first=!ready||!mode.equals(next);ready=true;mode=next;snapshot=data;host.ready(true);overlay.setVisibility(View.VISIBLE);
        if(mode.equals("login")){
            host.active(false);loginStatus.setText(data.optString("message"));loginButton.setEnabled(!data.optBoolean("busy"));
            render();if(first)username.requestFocus();return;
        }
        JSONObject request=data.optJSONObject("nativeRequest");
        if(request!=null&&!request.optBoolean("pending")){command("native-clear",null);if(request.optString("id").matches("[a-f0-9]{32}"))host.nativeLive(request.optString("id"));else if(request.has("error"))choices(request.optString("error"),new String[]{"Back"},i->{});}
        if(labPending&&!data.optBoolean("active")){labPending=false;host.decoderLab();}
        boolean active=data.optBoolean("active"), stopped=!active&&state.active;host.active(active);
        if(!active&&state.active)state.stopped();else state.active=active;
        nowTitle.setText(data.optString("title","TaoHub"));nowMeta.setText(data.optString("channel"));status.setText(data.optString("message"));pause.setText(data.optBoolean("paused")?"Play":"Pause");
        browseMessage.setText(data.optString("message"));dataStatus.setText(data.optString("dataStatus"));
        renderList();render();showConsent(data.optJSONObject("consent"));if(first||stopped){state.mode=TvState.Mode.BROWSE;render();focusList();}
    }
    private void showConsent(JSONObject request){
        if(request==null){if(consentDialog!=null){consentDialog.dismiss();consentDialog=null;}consentToken=0;return;}
        int token=request.optInt("token");if(token<=0||token==consentToken)return;
        if(dialog!=null)dialog.dismiss();if(consentDialog!=null)consentDialog.dismiss();consentToken=token;dialogOpen=true;
        java.util.function.Consumer<Boolean> answer=allow->{try{command("consent",new JSONObject().put("token",token).put("allow",allow));}catch(JSONException ignored){}};
        consentDialog=new AlertDialog.Builder(activity).setTitle(request.optString("title")).setMessage(request.optString("message"))
            .setPositiveButton("Send once",(d,w)->answer.accept(true)).setNegativeButton("Cancel",(d,w)->answer.accept(false)).setOnCancelListener(d->answer.accept(false)).create();
        consentDialog.setOnDismissListener(d->{dialogOpen=false;state.touch(SystemClock.elapsedRealtime());});consentDialog.show();consentDialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();
    }
    private String key(JSONObject row){return row==null?"":row.optString("key");}
    private void renderList(){
        JSONArray all=snapshot.optJSONArray(category.equals("dvr")?"recordings":"channels");if(all==null)all=new JSONArray();
        ArrayList<JSONObject> next=new ArrayList<>();ArrayList<String> labels=new ArrayList<>();StringBuilder identity=new StringBuilder(category).append(query).append(tag);
        for(int i=0;i<Math.min(2000,all.length());i++){
            JSONObject r=all.optJSONObject(i);if(r==null)continue;
            if(category.equals("fav")&&!r.optBoolean("favourite"))continue;
            if(!category.equals("dvr")&&!tagMatches(r))continue;
            String name=r.optString("name"),programme=r.optString("programme");
            if(!(name+" "+r.optString("number")+" "+programme).toLowerCase(Locale.ROOT).contains(query.toLowerCase(Locale.ROOT)))continue;
            next.add(r);String label=(r.optBoolean("selected")?"▶ ":"")+(r.optBoolean("favourite")?"★ ":"")+r.optString("number")+"  "+name+"\n"+programme;
            labels.add(label);identity.append(key(r)).append(label);
        }
        if(!signature.equals(identity.toString())){
            int position=Math.max(0,list.getSelectedItemPosition());String selected=position<visible.size()?key(visible.get(position)):"";
            visible.clear();visible.addAll(next);signature=identity.toString();adapter.clear();adapter.addAll(labels);adapter.notifyDataSetChanged();
            for(int i=0;i<visible.size();i++)if(key(visible.get(i)).equals(selected)){position=i;break;}
            if(!visible.isEmpty())list.setSelection(Math.min(position,visible.size()-1));
        }
        heading.setText((category.equals("dvr")?"Recordings":category.equals("fav")?"Favourites":"Live channels")+" · "+visible.size()+(category.equals("dvr")||tag.isEmpty()?"":" · "+tagName)+(query.isEmpty()?"":" · "+query));
        empty.setText(category.equals("dvr")?snapshot.optString("recordingsMessage","No recordings"):"No matching channels. Try Live or clear Search.");
        liveTab.setSelected(category.equals("live"));favTab.setSelected(category.equals("fav"));dvrTab.setSelected(category.equals("dvr"));
    }
    private void render(){
        boolean login=mode.equals("login");loginPanel.setVisibility(login?View.VISIBLE:View.GONE);
        drawer.setVisibility(!login&&state.mode==TvState.Mode.BROWSE?View.VISIBLE:View.GONE);
        View strip=(View)bar.getParent();boolean controls=!login&&state.mode==TvState.Mode.CONTROLS;
        strip.setVisibility(controls?View.VISIBLE:View.GONE);
        boolean preview=!login&&state.mode==TvState.Mode.BROWSE;
        info.setVisibility(controls||(preview&&state.active)?View.VISIBLE:View.GONE);
        FrameLayout.LayoutParams placement=(FrameLayout.LayoutParams)info.getLayoutParams();
        int left=preview?drawer.getLayoutParams().width+dp(40):0,bottom=preview?dp(28):dp(82);
        if(placement.leftMargin!=left||placement.bottomMargin!=bottom){placement.leftMargin=left;placement.bottomMargin=bottom;info.setLayoutParams(placement);}
        if(ready&&!login&&(previewLayout==null||previewLayout!=preview)){
            previewLayout=preview;
            try{command("layout",new JSONObject().put("left",preview?Math.min(.6,(double)(drawer.getLayoutParams().width+dp(40))/activity.getResources().getDisplayMetrics().widthPixels):0));}catch(JSONException ignored){}
        }
        dataHint.setVisibility(!login&&state.mode==TvState.Mode.DATA?View.VISIBLE:View.GONE);
        if(ready&&!login&&state.mode==TvState.Mode.PLAYBACK)overlay.requestFocus();
    }
    private void focusList(){if(!visible.isEmpty()){list.requestFocus();if(list.getSelectedItemPosition()<0)list.setSelection(0);}else liveTab.requestFocus();}
    private void browse(){state.mode=TvState.Mode.BROWSE;render();for(int i=0;i<visible.size();i++)if(visible.get(i).optBoolean("selected")){list.setSelection(i);break;}focusList();}
    private void showControls(){if(!state.active){browse();return;}state.controls(SystemClock.elapsedRealtime());render();bar.getChildAt(0).requestFocus();}
    private void category(String value){category=value;signature="";state.mode=TvState.Mode.BROWSE;if(value.equals("dvr"))command("recordings",null);renderList();render();focusList();}
    private void tune(int position){
        if(position<0||position>=visible.size())return;JSONObject row=visible.get(position);
        try{command(category.equals("dvr")?"recording":"tune",new JSONObject().put("key",key(row)));state.tuned();render();}
        catch(JSONException ignored){}
    }
    private void command(String action,JSONObject arg){
        if(disposed)return;String script="window.TaoTV && window.TaoTV.command("+JSONObject.quote(action)+","+(arg==null?"{}":arg.toString())+")";
        host.evaluate(script,result->{});
    }
    private void choices(String title,String[] labels,java.util.function.IntConsumer chosen){
        if(dialog!=null)dialog.dismiss();dialogOpen=true;
        dialog=new AlertDialog.Builder(activity).setTitle(title).setItems(labels,(d,index)->{dialogOpen=false;chosen.accept(index);}).setNegativeButton("Back",null).create();
        final AlertDialog current=dialog;
        dialog.setOnDismissListener(d->{if(dialog!=current)return;dialogOpen=false;state.touch(SystemClock.elapsedRealtime());if(ready&&!mode.equals("login")){render();if(state.mode==TvState.Mode.BROWSE)focusList();else if(state.mode==TvState.Mode.CONTROLS)bar.getChildAt(0).requestFocus();else overlay.requestFocus();}});dialog.show();
    }
    private void search(){
        EditText input=field("Channel / programme name",false);input.setText(query);dialogOpen=true;
        dialog=new AlertDialog.Builder(activity).setTitle("Search "+(category.equals("dvr")?"recordings":"channels")).setView(input).setPositiveButton("Search",(d,w)->{query=input.getText().toString().trim();signature="";renderList();focusList();}).setNeutralButton("Clear",(d,w)->{query="";signature="";renderList();focusList();}).setNegativeButton("Back",null).create();
        dialog.setOnDismissListener(d->{dialogOpen=false;focusList();});dialog.show();input.requestFocus();
    }
    private boolean tagMatches(JSONObject row){
        ArrayList<String> ids=new ArrayList<>();JSONArray values=row.optJSONArray("tags");
        if(values!=null)for(int i=0;i<Math.min(values.length(),128);i++)ids.add(values.optString(i));
        return TvState.matchesTag(tag,ids);
    }
    private void tags(){
        ArrayList<String> ids=new ArrayList<>(Arrays.asList("","~untagged"));
        ArrayList<String> names=new ArrayList<>(Arrays.asList("All tags","Untagged"));
        JSONArray values=snapshot.optJSONArray("tags");if(values!=null)for(int i=0;i<Math.min(values.length(),2000);i++){JSONObject v=values.optJSONObject(i);if(v!=null){ids.add(v.optString("id"));names.add(v.optString("name"));}}
        String[] labels=new String[names.size()];for(int i=0;i<labels.length;i++)labels[i]=(ids.get(i).equals(tag)?"✓ ":"")+names.get(i);
        choices("Channel tags",labels,index->{tag=ids.get(index);tagName=names.get(index);signature="";if(category.equals("dvr"))category="live";renderList();browse();});
    }
    private void settings(){choices("TV settings",new String[]{"Playback quality","Subtitles","Audio track","Sign in / switch account","Server address / reload","On-device decoder test","Native live test (2 minutes)"},i->{if(i==0)quality();else if(i==1)chooseSetting("subtitle");else if(i==2)chooseSetting("audio");else if(i==3)host.signIn();else if(i==4)host.menu();else if(i==5)requestLab();else {if(!state.active||snapshot.optBoolean("recording")){choices("Play a live MPEG-2 / AAC channel first",new String[]{"Back"},n->{});return;}choices("Native experiment · stops normal playback",new String[]{"Start two-minute test","Back"},n->{if(n==0)command("native-start",null);});}});}
    private void requestLab(){
        if(!state.active){host.decoderLab();return;}
        choices("Stop playback before the offline test?",new String[]{"Stop and run local decoder test","Back"},i->{if(i==0){labPending=true;command("stop",null);}});
    }
    private void quality(){choices("Playback quality",new String[]{"Video codec / audio only","Resolution","Video bitrate","Frame rate","Audio bitrate"},i->chooseSetting(new String[]{"codec","resolution","bitrate","frame-rate","audio-bitrate"}[i]));}
    private void chooseSetting(String id){
        JSONArray fields=snapshot.optJSONArray("settings");if(fields==null)return;
        for(int i=0;i<fields.length();i++){JSONObject field=fields.optJSONObject(i);if(field==null||!field.optString("id").equals(id))continue;
            if(field.optBoolean("disabled")){choices("Unavailable for this stream",new String[]{"Back"},n->{});return;}
            JSONArray values=field.optJSONArray("options");ArrayList<JSONObject> allowed=new ArrayList<>();ArrayList<String> names=new ArrayList<>();
            if(values!=null)for(int j=0;j<Math.min(values.length(),100);j++){JSONObject option=values.optJSONObject(j);if(option!=null&&!option.optBoolean("disabled")){allowed.add(option);names.add((option.optString("value").equals(field.optString("value"))?"✓ ":"")+option.optString("label"));}}
            choices(id,names.toArray(new String[0]),index->{try{command("setting",new JSONObject().put("id",id).put("value",allowed.get(index).optString("value")));}catch(JSONException ignored){}});return;
        }
    }
    private void enterData(){if(!snapshot.optBoolean("canData"))return;if(!snapshot.optBoolean("dataActive"))command("data",null);state.mode=TvState.Mode.DATA;render();overlay.requestFocus();}
    private void dataKey(int key){try{command("data-key",new JSONObject().put("key",key));}catch(JSONException ignored){}}
    private void dataMenu(){
        if(!snapshot.optBoolean("canData")){choices("Data broadcast unavailable",new String[]{"Back"},i->{});return;}
        choices("Data broadcast",new String[]{"Open / use receiver remote","Blue","Red","Green","Yellow","Number keys","Receiver Back","Close data broadcast"},i->{
            if(i==7){command("close-data",null);showControls();return;}
            if(i==5){String[] digits=new String[10];for(int j=0;j<10;j++)digits[j]=String.valueOf(j);choices("Receiver number",digits,n->{enterData();dataKey(n+5);});return;}
            enterData();if(i>=1&&i<=4)dataKey(20+i);if(i==6)dataKey(19);
        });
    }
    private void sleepMenu(){
        if(!snapshot.optBoolean("sleep")){choices("Sleep timer requires a newer TaoHub server",new String[]{"Back"},i->{});return;}
        choices(snapshot.optString("sleepLabel","Sleep timer")+"\n"+snapshot.optString("sleepStatus"),new String[]{"Start · 15 minutes","Start · 30 minutes","Start · 60 minutes","Start · 90 minutes","Start · 120 minutes","Custom duration / save default","Cancel timer"},i->{
            if(i==5){sleepCustom();return;}sleep(i==6?"cancel":"start",i==6?30:new int[]{15,30,60,90,120}[i]);
        });
    }
    private void sleep(String action,int minutes){try{command("sleep",new JSONObject().put("action",action).put("minutes",minutes));}catch(JSONException ignored){}}
    private void sleepCustom(){
        EditText value=field("Minutes · 1–1440",false);value.setInputType(InputType.TYPE_CLASS_NUMBER);value.setText("30");dialogOpen=true;
        dialog=new AlertDialog.Builder(activity).setTitle("Sleep timer · off until started").setView(value).setPositiveButton("Start",null).setNeutralButton("Save default",null).setNegativeButton("Back",null).create();
        dialog.setOnDismissListener(d->{dialogOpen=false;state.touch(SystemClock.elapsedRealtime());});dialog.show();
        final AlertDialog current=dialog;
        for(int which:new int[]{AlertDialog.BUTTON_POSITIVE,AlertDialog.BUTTON_NEUTRAL})current.getButton(which).setOnClickListener(v->{
            int minutes;try{minutes=Integer.parseInt(value.getText().toString());}catch(NumberFormatException invalid){minutes=0;}
            if(minutes<1||minutes>1440){value.setError("Choose 1–1440 whole minutes");return;}
            sleep(which==AlertDialog.BUTTON_POSITIVE?"start":"save",minutes);current.dismiss();
        });value.requestFocus();
    }
    private void more(){choices("Playback",new String[]{"Reconnect","Audio track","Favourite / unfavourite","Sleep timer","Recording: back 30 seconds","Recording: forward 30 seconds","Stop playback","Server / reload","Open in VLC (HLS)"},i->{
        if(i==0)command("reconnect",null);else if(i==1)chooseSetting("audio");else if(i==2){JSONArray rows=snapshot.optJSONArray("channels");if(rows!=null)for(int j=0;j<rows.length();j++){JSONObject r=rows.optJSONObject(j);if(r!=null&&r.optBoolean("selected")){try{command("favourite",new JSONObject().put("key",key(r)));}catch(JSONException ignored){}break;}}}
        else if(i==3)sleepMenu();
        else if(i==4||i==5){try{command("seek",new JSONObject().put("seconds",i==4?-30:30));}catch(JSONException ignored){}}
        else if(i==6){command("stop",null);state.stopped();browse();}else if(i==8)host.openVlc();else host.menu();
    });}
    public boolean back(){
        if(!ready||dialogOpen)return false;if(mode.equals("login"))return false;
        if(state.back()){render();if(state.mode==TvState.Mode.BROWSE)focusList();else overlay.requestFocus();return true;}
        dialogOpen=true;dialog=new AlertDialog.Builder(activity).setTitle("Exit TaoHub?").setMessage("Playback will stop.").setPositiveButton("Exit",(d,w)->{exiting=true;command("release",null);handler.postDelayed(()->{if(!disposed&&exiting)activity.finish();},5000);}).setNegativeButton("Keep watching",(d,w)->{if(state.active){state.mode=TvState.Mode.PLAYBACK;render();}else focusList();}).create();dialog.setOnDismissListener(d->dialogOpen=false);dialog.show();return true;
    }
    public boolean handleKey(KeyEvent event){
        if(!ready||mode.equals("login")||dialogOpen)return false;
        int key=event.getKeyCode();boolean down=event.getAction()==KeyEvent.ACTION_DOWN;
        if(key==KeyEvent.KEYCODE_BACK){if(down&&event.getRepeatCount()==0)back();return true;}
        if(key==KeyEvent.KEYCODE_MENU){if(down&&event.getRepeatCount()==0){if(state.mode==TvState.Mode.DATA)dataMenu();else settings();}return true;}
        if(key==KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE){if(down&&event.getRepeatCount()==0)command("play",null);return true;}
        if(key==KeyEvent.KEYCODE_CHANNEL_UP||key==KeyEvent.KEYCODE_CHANNEL_DOWN){if(down&&event.getRepeatCount()==0)zap(key==KeyEvent.KEYCODE_CHANNEL_UP?1:-1);return true;}
        if(state.mode==TvState.Mode.DATA){
            int code=0;switch(key){case KeyEvent.KEYCODE_DPAD_UP:code=1;break;case KeyEvent.KEYCODE_DPAD_DOWN:code=2;break;case KeyEvent.KEYCODE_DPAD_LEFT:code=3;break;case KeyEvent.KEYCODE_DPAD_RIGHT:code=4;break;case KeyEvent.KEYCODE_DPAD_CENTER:case KeyEvent.KEYCODE_ENTER:code=18;break;case KeyEvent.KEYCODE_PROG_BLUE:code=21;break;case KeyEvent.KEYCODE_PROG_RED:code=22;break;case KeyEvent.KEYCODE_PROG_GREEN:code=23;break;case KeyEvent.KEYCODE_PROG_YELLOW:code=24;break;}
            if(key>=KeyEvent.KEYCODE_0&&key<=KeyEvent.KEYCODE_9)code=key-KeyEvent.KEYCODE_0+5;
            if(code>0){if(down&&(event.getRepeatCount()==0||code<=4))dataKey(code);return true;}
        }
        if(state.mode==TvState.Mode.PLAYBACK){
            if(key==KeyEvent.KEYCODE_DPAD_UP||key==KeyEvent.KEYCODE_DPAD_DOWN||key==KeyEvent.KEYCODE_DPAD_LEFT){if(down&&event.getRepeatCount()==0)browse();return true;}
            if(key==KeyEvent.KEYCODE_DPAD_CENTER||key==KeyEvent.KEYCODE_ENTER||key==KeyEvent.KEYCODE_DPAD_RIGHT){if(down&&event.getRepeatCount()==0)showControls();return true;}
        }
        if(down)state.touch(SystemClock.elapsedRealtime());return false;
    }
    private void zap(int step){
        JSONArray all=snapshot.optJSONArray("channels");ArrayList<JSONObject> rows=new ArrayList<>();
        if(all!=null)for(int i=0;i<Math.min(all.length(),2000);i++){JSONObject r=all.optJSONObject(i);if(r!=null&&tagMatches(r)&&(!category.equals("fav")||r.optBoolean("favourite")))rows.add(r);}
        if(rows.isEmpty())return;int at=-1;for(int i=0;i<rows.size();i++)if(rows.get(i).optBoolean("selected")){at=i;break;}
        int next=at<0?0:(at+step+rows.size())%rows.size();try{command("tune",new JSONObject().put("key",key(rows.get(next))));state.tuned();render();}catch(JSONException ignored){}
    }
}
