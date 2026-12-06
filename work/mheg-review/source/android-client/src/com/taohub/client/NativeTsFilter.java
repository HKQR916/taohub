package com.taohub.client;
import java.io.ByteArrayOutputStream;
import java.util.*;
/** Forward PSI/data, plus adaptation-only PCR; compressed AV stays out of JS. */
public final class NativeTsFilter {
    private final Set<Integer> keep=new HashSet<>();
    private final int pcr;
    private byte[] tail=new byte[0];
    public NativeTsFilter(int pmt,int pcr,int[] data){this.pcr=pcr;for(int pid:new int[]{0,16,17,18,20,36,39,pmt})keep.add(pid);for(int pid:data)keep.add(pid);}
    public synchronized byte[] feed(byte[] bytes,int count){
        byte[] input=new byte[tail.length+count];System.arraycopy(tail,0,input,0,tail.length);System.arraycopy(bytes,0,input,tail.length,count);
        ByteArrayOutputStream result=new ByteArrayOutputStream();int offset=0;
        for(;offset+188<=input.length;offset+=188){
            if((input[offset]&255)!=0x47)throw new IllegalArgumentException("Unaligned transport");
            int pid=((input[offset+1]&31)<<8)|(input[offset+2]&255);
            if(pid==pcr){
                int control=(input[offset+3]>>4)&3;
                if((control==2||control==3)&&(input[offset+4]&255)>=7&&(input[offset+5]&16)!=0){
                    byte[] packet=new byte[188];Arrays.fill(packet,(byte)255);System.arraycopy(input,offset,packet,0,Math.min(188,5+(input[offset+4]&255)));packet[1]&=~0x40;packet[3]=(byte)((packet[3]&15)|0x20);packet[4]=(byte)183;result.write(packet,0,188);
                }
            }else if(keep.contains(pid))result.write(input,offset,188);
        }
        tail=Arrays.copyOfRange(input,offset,input.length);return result.toByteArray();
    }
}
