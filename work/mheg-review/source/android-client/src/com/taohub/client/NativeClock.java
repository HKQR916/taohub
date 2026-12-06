package com.taohub.client;
/** Audio sample clock -> original 33-bit MPEG-TS timeline. No wall clock / EPG edits. */
public final class NativeClock {
    private final double rawBase;
    private double firstInput=Double.NaN,firstOutput=Double.NaN;
    private int rate;
    private long wraps,previous;
    public NativeClock(long firstAudioPts){rawBase=firstAudioPts/90000.0;}
    public synchronized void input(long ptsUs){if(Double.isNaN(firstInput))firstInput=ptsUs/1000000.0;}
    public synchronized void output(long ptsUs,int sampleRate){if(Double.isNaN(firstOutput)){firstOutput=ptsUs/1000000.0;rate=sampleRate;}}
    public synchronized double media(long head){
        if(Double.isNaN(firstOutput)||rate<=0)return Double.NaN;
        long value=head&0xffffffffL;if(value<previous&&previous-value>0x80000000L)wraps+=0x100000000L;previous=value;
        return firstOutput+(wraps+value)/((double)rate);
    }
    public synchronized double raw(long head){double time=media(head);return Double.isNaN(time)||Double.isNaN(firstInput)?Double.NaN:rawBase+time-firstInput;}
}
