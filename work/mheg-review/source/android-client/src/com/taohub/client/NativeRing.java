package com.taohub.client;
import java.io.IOException;
/** Bounded sequential transport cache, with short backwards reads for sniffing. */
public final class NativeRing {
    private final byte[] bytes;
    private long start,end;
    private boolean closed;
    public NativeRing(int capacity){if(capacity<188)throw new IllegalArgumentException();bytes=new byte[capacity];}
    public synchronized boolean append(byte[] data,int count){
        if(closed)return false;if(count<0||count>data.length||count>bytes.length)throw new IllegalArgumentException();
        for(int i=0;i<count;i++)bytes[(int)((end+i)%bytes.length)]=data[i];
        end+=count;start=Math.max(start,end-bytes.length);notifyAll();return true;
    }
    public synchronized int read(long position,byte[] target,int offset,int size)throws IOException{
        if(position<0||offset<0||size<0||offset>target.length-size)throw new IOException("Invalid native buffer request");
        if(size==0)return 0;
        long deadline=System.nanoTime()+15000000000L;
        while(position>=end&&!closed){
            if(position>end)throw new IOException("Native extractor requested data beyond the stream");
            if(System.nanoTime()>deadline)throw new IOException("Native stream read timed out");
            try{wait(250);}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException("Native stream interrupted");}
        }
        if(position<start)throw new IOException("Native playback fell behind its bounded buffer");
        if(position==end)return closed?-1:0;
        int count=(int)Math.min(size,end-position);
        for(int i=0;i<count;i++)target[offset+i]=bytes[(int)((position+i)%bytes.length)];return count;
    }
    public synchronized long end(){return end;}
    public synchronized void close(){closed=true;notifyAll();}
}
