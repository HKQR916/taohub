package com.taohub.client;

import android.media.*;
import android.os.Build;
import android.view.Surface;
import java.io.*;
import java.nio.ByteBuffer;

/** Experimental platform decoder. One extractor, AAC audio is the presentation clock. */
public final class NativePlayer implements AutoCloseable {
    public interface Listener { void status(String text); void failed(String text); }
    private final NativeRing ring;
    private final NativeClock clock;
    private final Listener listener;
    private volatile boolean closed;
    private volatile AudioTrack track;
    private MediaCodec video,audio;
    private Thread extractorThread, audioThread, videoThread;
    public NativePlayer(NativeRing ring,long firstAudioPts,Listener listener){this.ring=ring;clock=new NativeClock(firstAudioPts);this.listener=listener;}
    public void start(Surface surface){extractorThread=new Thread(()->run(surface),"taohub-native-extractor");extractorThread.start();}
    public double rawTime(){AudioTrack t=track;return t==null?Double.NaN:clock.raw(t.getPlaybackHeadPosition());}
    private double mediaTime(){AudioTrack t=track;return t==null?Double.NaN:clock.media(t.getPlaybackHeadPosition());}
    private void fail(){if(!closed){listener.failed("Native decoder stopped. Return to TaoHub and use normal playback.");close();}}
    private String hardware(MediaFormat format)throws IOException{
        String mime=format.getString(MediaFormat.KEY_MIME);
        for(MediaCodecInfo info:new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()){
            if(info.isEncoder())continue;String name=info.getName();
            boolean hw=Build.VERSION.SDK_INT>=29?info.isHardwareAccelerated():!(name.startsWith("OMX.google.")||name.startsWith("c2.android.")||name.toLowerCase(java.util.Locale.ROOT).contains("ffmpeg"));
            if(!hw)continue;
            for(String type:info.getSupportedTypes())if(type.equals(mime)&&info.getCapabilitiesForType(type).isFormatSupported(format))return name;
        }
        throw new IOException("No supported platform hardware decoder");
    }
    private void run(Surface surface){
        MediaExtractor extractor=new MediaExtractor();
        try{
            extractor.setDataSource(new MediaDataSource(){
                public int readAt(long position,byte[] buffer,int offset,int size)throws IOException{return ring.read(position,buffer,offset,size);}
                public long getSize(){return -1;}
                public void close(){ring.close();}
            });
            int vi=-1,ai=-1;MediaFormat vf=null,af=null;
            for(int i=0;i<extractor.getTrackCount();i++){
                MediaFormat f=extractor.getTrackFormat(i);String mime=f.getString(MediaFormat.KEY_MIME);
                if(vi<0&&"video/mpeg2".equals(mime)){vi=i;vf=f;}
                if(ai<0&&"audio/mp4a-latm".equals(mime)){ai=i;af=f;}
            }
            if(vi<0||ai<0)throw new IOException("Unsupported native test tracks");
            String decoder=hardware(vf);video=MediaCodec.createByCodecName(decoder);audio=MediaCodec.createDecoderByType(af.getString(MediaFormat.KEY_MIME));
            video.configure(vf,surface,null,0);audio.configure(af,null,null,0);video.start();audio.start();
            listener.status("Actual video decoder: "+video.getName()+" · "+vf.getInteger(MediaFormat.KEY_WIDTH)+"×"+vf.getInteger(MediaFormat.KEY_HEIGHT)+"\n120-second experiment · ARIB/BML decoded locally · deinterlacing needs visual verification");
            extractor.selectTrack(vi);extractor.selectTrack(ai);
            audioThread=new Thread(this::audioOutput,"taohub-native-audio");videoThread=new Thread(this::videoOutput,"taohub-native-video");audioThread.start();videoThread.start();
            while(!closed){
                int index=extractor.getSampleTrackIndex();if(index<0)throw new IOException("Transport ended");
                MediaCodec codec=index==vi?video:audio;int input=codec.dequeueInputBuffer(10000);if(input<0)continue;
                ByteBuffer buffer=codec.getInputBuffer(input);int count=extractor.readSampleData(buffer,0);if(count<0)throw new IOException("Sample ended");
                long pts=extractor.getSampleTime();if(index==ai)clock.input(pts);
                codec.queueInputBuffer(input,0,count,pts,0);extractor.advance();
            }
        }catch(Exception error){fail();}
        finally{
            closed=true;ring.close();
            join(audioThread);join(videoThread);
            try{extractor.release();}catch(RuntimeException ignored){}
            release(video);release(audio);
        }
    }
    private void audioOutput(){
        MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();AudioTrack sink=null;int rate=0;
        try{
            while(!closed){int index=audio.dequeueOutputBuffer(info,10000);
                if(index==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                    if(sink!=null)throw new IOException("Audio format changed");
                    MediaFormat format=audio.getOutputFormat();rate=format.getInteger(MediaFormat.KEY_SAMPLE_RATE);int channels=format.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                    if(rate<8000||rate>96000||channels<1||channels>2)throw new IOException("Unsupported audio format");
                    int encoding=format.containsKey(MediaFormat.KEY_PCM_ENCODING)?format.getInteger(MediaFormat.KEY_PCM_ENCODING):AudioFormat.ENCODING_PCM_16BIT;
                    if(encoding!=AudioFormat.ENCODING_PCM_16BIT)throw new IOException("Unsupported PCM encoding");
                    int mask=channels==1?AudioFormat.CHANNEL_OUT_MONO:AudioFormat.CHANNEL_OUT_STEREO;
                    int size=AudioTrack.getMinBufferSize(rate,mask,encoding);if(size<=0)throw new IOException("No audio output");
                    sink=new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build()).setAudioFormat(new AudioFormat.Builder().setEncoding(encoding).setSampleRate(rate).setChannelMask(mask).build()).setBufferSizeInBytes(Math.max(size,rate*channels*2/5)).setTransferMode(AudioTrack.MODE_STREAM).build();track=sink;
                }else if(index>=0){
                    ByteBuffer buffer=audio.getOutputBuffer(index);
                    if(info.size>0&&sink!=null){clock.output(info.presentationTimeUs,rate);buffer.position(info.offset);buffer.limit(info.offset+info.size);
                        while(buffer.hasRemaining()&&!closed){int count=sink.write(buffer,buffer.remaining(),AudioTrack.WRITE_NON_BLOCKING);if(count<0)throw new IOException("Audio output failed");if(sink.getPlayState()!=AudioTrack.PLAYSTATE_PLAYING)sink.play();if(count==0)Thread.sleep(3);}
                    }
                    audio.releaseOutputBuffer(index,false);
                }
            }
        }catch(Exception error){fail();}finally{track=null;if(sink!=null){try{sink.pause();sink.flush();sink.release();}catch(RuntimeException ignored){}}}
    }
    private void videoOutput(){
        MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
        try{while(!closed){int index=video.dequeueOutputBuffer(info,10000);if(index<0)continue;
            double now=mediaTime();long waitStart=System.nanoTime();
            while(!closed&&(Double.isNaN(now)||info.presentationTimeUs/1000000.0-now>.025)){
                if(System.nanoTime()-waitStart>10000000000L)throw new IOException("Audio/video clock stalled");Thread.sleep(5);now=mediaTime();
            }
            if(!closed)video.releaseOutputBuffer(index,info.presentationTimeUs/1000000.0-now>-.25);
        }}catch(Exception error){fail();}
    }
    private void release(MediaCodec codec){if(codec!=null)try{codec.stop();codec.release();}catch(RuntimeException ignored){}}
    private void join(Thread thread){if(thread!=null&&thread!=Thread.currentThread())try{thread.join(2000);}catch(InterruptedException error){Thread.currentThread().interrupt();}}
    @Override public void close(){closed=true;ring.close();}
}
