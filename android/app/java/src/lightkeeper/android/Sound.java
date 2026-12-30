package lightkeeper.android;

import android.media.*;
import java.nio.*;

/** The sound of an emote, next to that of the game. What the PC does in loader/src/sound.c: the server has it, and says which one plays now. */
final class Sound {
    interface Source { byte[] get(int number); }
    private static final int[] STEPS = new int[89];
    static {
        String all = "7 8 9 10 11 12 13 14 16 17 19 21 23 25 28 31 34 37 41 45 50 55 60 66 73 80 88 97 107 118 130 143 157 173 190 209 230 253 279 307 337 371 408 449 494 544 598 658 724 796 876 963 "
            + "1060 1166 1282 1411 1552 1707 1878 2066 2272 2499 2749 3024 3327 3660 4026 4428 4871 5358 5894 6484 7132 7845 8630 9493 10442 11487 12635 13899 15289 16818 18500 20350 22385 24623 27086 "
            + "29794 32767";
        int k = 0;
        for (String one : all.split(" ")) STEPS[k++] = Integer.parseInt(one);
    }
    int rate, count, loop, end;
    short[] samples;

    /** Null if it is none. The samples go up to `end`, with silence where there is no sound. */
    static Sound read(byte[] d) {
        if (d == null || d.length < 24 || d[0] != 'L' || d[1] != 'K' || d[2] != 'S' || d[3] != 'N' || d[4] != '1') return null;
        ByteBuffer b = ByteBuffer.wrap(d).order(ByteOrder.LITTLE_ENDIAN);
        Sound s = new Sound();
        s.rate = b.getInt(8); s.count = b.getInt(12); s.loop = b.getInt(16); s.end = b.getInt(20);
        long blocks = (s.count + 255L) / 256;
        if (s.rate < 4000 || s.rate > 48000 || s.count <= 0 || 24 + blocks * 132 > d.length || s.end < 0 || s.loop < 0 || s.end > 0 && s.loop >= s.end || s.end > 20 * 60 * s.rate) return null;
        s.samples = new short[s.end > 0 ? s.end : s.count];
        for (int k = 0; k < blocks; k++) {
            int at = 24 + k * 132, value = b.getShort(at), index = Math.min(88, d[at + 2] & 255);
            s.put(k * 256, value);  // the first one is in the head of the block, and the last half byte is empty
            for (int i = 0; i < 255; i++) {
                int n = d[at + 4 + i / 2] >> (i % 2 * 4) & 15, step = STEPS[index];
                int by = (step >> 3) + ((n & 4) != 0 ? step : 0) + ((n & 2) != 0 ? step >> 1 : 0) + ((n & 1) != 0 ? step >> 2 : 0);
                value = Math.max(-32768, Math.min(32767, value + ((n & 8) != 0 ? -by : by)));
                index = Math.max(0, Math.min(88, index + ((n & 7) < 4 ? -1 : ((n & 7) - 3) * 2)));
                s.put(k * 256 + 1 + i, value);
            }
        }
        return s;
    }

    private void put(int at, int value) { if (at < samples.length && at < count) samples[at] = (short) value; }

    private static int now;
    private static AudioTrack track;
    private static float loud = 1;
    /** Of the menu's line sound|NUMBER|MS|VOLUME; 0: none. Not on the main thread. */
    static synchronized void say(int number, int ms, int volume, Source from) {
        loud = Math.max(0, Math.min(100, volume)) / 100f;
        loud *= loud;
        if (number == now) { if (track != null) track.setVolume(loud); return; }
        now = number;
        if (track != null) { try { track.pause(); track.flush(); } catch (IllegalStateException e) { /* it has ended */ } track.release(); track = null; }
        if (number == 0) return;
        long begin = android.os.SystemClock.uptimeMillis() - Math.max(0, ms);
        Sound s = read(from.get(number));
        if (s == null) { android.util.Log.w("lightkeeper", "sound: number " + number + " cannot be played"); return; }
        try {
            AudioTrack t = new AudioTrack(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build(),
                new AudioFormat.Builder().setSampleRate(s.rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build(),
                s.samples.length * 2, AudioTrack.MODE_STATIC, AudioManager.AUDIO_SESSION_ID_GENERATE);
            t.write(s.samples, 0, s.samples.length);
            long at = (android.os.SystemClock.uptimeMillis() - begin) * s.rate / 1000;
            if (s.end > 0) { t.setLoopPoints(s.loop, s.end, -1); if (at >= s.end) at = s.loop + (at - s.loop) % (s.end - s.loop); }
            if (at < s.samples.length) { t.setPlaybackHeadPosition((int) at); t.setVolume(loud); t.play(); }
            track = t;
        } catch (RuntimeException e) { android.util.Log.w("lightkeeper", "sound: " + e); }
    }
}
