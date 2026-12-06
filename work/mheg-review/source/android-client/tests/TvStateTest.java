package com.taohub.client;
public final class TvStateTest {
 private static int count;
 private static void check(boolean value,String message){count++;if(!value)throw new AssertionError(message);}
 public static void main(String[] args){
  check(TvState.matchesTag("",java.util.Arrays.asList("a")),"all tags");
  check(TvState.matchesTag("a",java.util.Arrays.asList("a","b")),"multi-tag match");
  check(!TvState.matchesTag("c",java.util.Arrays.asList("a","b")),"unmatched excluded");
  check(TvState.matchesTag("~untagged",java.util.Collections.emptyList()),"untagged included");
  check(!TvState.matchesTag("~untagged",java.util.Arrays.asList("a")),"tagged excluded from untagged");
  check(!TvState.matchesTag("a",java.util.Collections.emptyList()),"untagged excluded from named tag");
  TvState s=new TvState();check(s.mode==TvState.Mode.BROWSE,"starts at channels");check(!s.active,"no auto-play");check(!s.back(),"browse Back asks exit");
  s.tuned();check(s.active&&s.mode==TvState.Mode.PLAYBACK,"OK watch full screen");check(s.back()&&s.mode==TvState.Mode.BROWSE,"Back opens channels");check(!s.back(),"second Back asks exit");
  s.tuned();s.controls(100);check(s.mode==TvState.Mode.CONTROLS,"OK shows controls");s.tick(6099);check(s.mode==TvState.Mode.CONTROLS,"visible before idle timeout");s.tick(6100);check(s.mode==TvState.Mode.PLAYBACK,"idle hides controls");
  s.controls(7000);s.touch(12000);s.tick(17999);check(s.mode==TvState.Mode.CONTROLS,"remote input extends deadline");check(s.back()&&s.mode==TvState.Mode.PLAYBACK,"Back hides controls");
  s.mode=TvState.Mode.DATA;s.tick(999999);check(s.mode==TvState.Mode.DATA,"data remote not timed out");check(s.back()&&s.mode==TvState.Mode.PLAYBACK,"Back leaves data mode");
  s.mode=TvState.Mode.BROWSE;s.tick(Long.MAX_VALUE);check(s.mode==TvState.Mode.BROWSE,"browser list never hidden by idle");
  s.stopped();check(!s.active&&s.mode==TvState.Mode.BROWSE,"stop returns to list");s.mode=TvState.Mode.DATA;check(s.back()&&s.mode==TvState.Mode.BROWSE,"no active playback returns to browse");
  s.controls(0);s.tick(10000);check(s.mode==TvState.Mode.CONTROLS,"no playback controls cannot disappear into blank screen");
  System.out.println("Native TV state: "+count+" assertions passed");
 }
}
