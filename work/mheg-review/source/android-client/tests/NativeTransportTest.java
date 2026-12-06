package com.taohub.client;
import java.io.IOException;
import java.util.Arrays;
public final class NativeTransportTest {
 private static int count;
 private static void check(boolean value,String text){count++;if(!value)throw new AssertionError(text);}
 public static void main(String[] args)throws Exception{
  NativeRing ring=new NativeRing(376);byte[] input=new byte[300],out=new byte[300];for(int i=0;i<input.length;i++)input[i]=(byte)i;
  ring.append(input,300);check(ring.read(0,out,0,300)==300&&Arrays.equals(input,out),"sequential data");ring.append(input,300);
  try{ring.read(0,out,0,1);throw new AssertionError("old read");}catch(IOException expected){count++;}
  check(ring.read(300,out,0,300)==300&&Arrays.equals(input,out),"wrapped ring data");check(ring.read(600,out,0,0)==0,"zero read does not block");
  try{ring.read(601,out,0,1);throw new AssertionError("future read");}catch(IOException expected){count++;}
  ring.close();check(ring.read(600,out,0,1)==-1,"end of stream");check(!ring.append(input,3),"closed append refused");
  NativeClock clock=new NativeClock(900000);check(Double.isNaN(clock.raw(0)),"no invented clock");clock.input(2000000);clock.output(2100000,48000);
  check(Math.abs(clock.raw(48000)-11.1)<.00001,"audio clock mapped to original PTS");
  clock.media(0xfffffff0L);double after=clock.media(32);check(Math.abs(after-(2.1+(0x100000000L+32)/48000.0))<.00001,"unsigned audio head rollover");
  byte[] packets=new byte[188*4];Arrays.fill(packets,(byte)255);int[] pids={100,200,300,0};for(int i=0;i<4;i++){int at=i*188;packets[at]=0x47;packets[at+1]=(byte)(pids[i]>>8);packets[at+2]=(byte)pids[i];packets[at+3]=0x10;}
  packets[3]=0x30;packets[4]=7;packets[5]=0x10;
  NativeTsFilter filter=new NativeTsFilter(50,100,new int[]{300});byte[] a=filter.feed(Arrays.copyOfRange(packets,0,191),191),b=filter.feed(Arrays.copyOfRange(packets,191,packets.length),packets.length-191);
  check(a.length==188&&b.length==376,"filter keeps data and PSI across arbitrary network chunks");check((a[3]&0x30)==0x20&&(a[4]&255)==183,"PCR adaptation-only output");check(a[15]==(byte)255,"video payload not copied to JS");
  try{filter.feed(new byte[188],188);throw new AssertionError("alignment");}catch(IllegalArgumentException expected){count++;}
  System.out.println("Native transport / audio clock: "+count+" assertions passed");
 }
}
