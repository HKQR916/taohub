package com.taohub.client;

/** Pure TV overlay state; no DOM focus or browser navigation. */
public final class TvState {
    public static boolean matchesTag(String filter, java.util.List<String> tags) {
        if(filter.isEmpty())return true;
        if(filter.equals("~untagged"))return tags.isEmpty();
        return tags.contains(filter);
    }
    public enum Mode { BROWSE, PLAYBACK, CONTROLS, DATA }
    public Mode mode = Mode.BROWSE;
    public boolean active;
    private long hideAt;
    public void tuned() { active = true; mode = Mode.PLAYBACK; }
    public void stopped() { active = false; mode = Mode.BROWSE; }
    public void controls(long now) { mode = Mode.CONTROLS; touch(now); }
    public void touch(long now) { hideAt = now + 6000; }
    public void tick(long now) { if (mode == Mode.CONTROLS && active && now >= hideAt) mode = Mode.PLAYBACK; }
    public boolean back() {
        switch (mode) {
            case DATA: case CONTROLS: mode = active ? Mode.PLAYBACK : Mode.BROWSE; return true;
            case PLAYBACK: mode = Mode.BROWSE; return true;
            default: return false;
        }
    }
}
