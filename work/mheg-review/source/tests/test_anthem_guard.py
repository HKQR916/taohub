"""
Automated unit & FFmpeg end-to-end verification tests for TaoHub AnthemGuard.

Covers:
  1. HK channel rule matching (TVH tags, HK station names, radio exclusions).
  2. Real FFmpeg multi-codec TS audio muting & unmuting verification (stdlib only,
     no numpy required):
     - ADTS AAC (48kHz stereo)
     - LATM/LOAS AAC (48kHz stereo)
     - AC-3 2.0 & AC-3 5.1
     - E-AC-3 (48kHz stereo)
     - MP2 (48kHz stereo)
  3. Bundled `anthem_fp.npz` schema check, visual-primary intro/end-card state
     machine test, and full audio fingerprint E2E test (when numpy is installed).
"""

from __future__ import annotations

from array import array
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import anthem_guard  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or "/usr/local/bin/ffmpeg"


def _has_lavfi() -> bool:
    try:
        out = subprocess.check_output([FFMPEG, "-hide_banner", "-devices"], stderr=subprocess.DEVNULL, text=True)
        return "lavfi" in out
    except Exception:
        return False


def _make_tone_ts(path: str, codec_args: list, duration: float = 6.0, freq: int = 440, channels: int = 2) -> None:
    if _has_lavfi():
        cmd = [
            FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c=blue:s=320x180:r=25:d={duration}",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={duration}",
            *(["-af", "pan=5.1|FL=c0|FR=c0|FC=c0|LFE=0*c0|BL=c0|BR=c0"] if channels == 6 else []),
            "-c:v", "libx264", "-preset", "ultrafast", "-g", "25", "-pix_fmt", "yuv420p",
            *codec_args,
            "-f", "mpegts", path,
        ]
        subprocess.check_call(cmd)
        return
    # Minimal FFmpeg fallback without lavfi device
    sr = 48000
    n_samples = int(sr * duration)
    pcm = array("h")
    two_pi_f = 2.0 * math.pi * freq / sr
    for i in range(n_samples):
        val = int(12000 * math.sin(two_pi_f * i))
        for _ in range(channels):
            pcm.append(val)
    with tempfile.NamedTemporaryFile(suffix=".s16", delete=False) as tf:
        tf.write(pcm.tobytes())
        pcm_path = tf.name
    try:
        cmd = [
            FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "s16le", "-ar", str(sr), "-ac", str(channels), "-i", pcm_path,
            *codec_args,
            "-f", "mpegts", path,
        ]
        subprocess.check_call(cmd)
    finally:
        os.remove(pcm_path)


def _decode_pcm_rms_windows(ts_path: str, windows: list) -> list:
    """Decode audio from TS via FFmpeg (asserting clean decode) and compute dBFS RMS per (t0, t1)."""
    cmd = [
        FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", ts_path, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    stderr_txt = proc.stderr.decode("utf-8", "replace").strip()
    if stderr_txt:
        raise AssertionError(f"FFmpeg decode errors on {ts_path}: {stderr_txt}")
    samples = array("h")
    samples.frombytes(proc.stdout)
    out = []
    for t0, t1 in windows:
        s0 = max(0, int(t0 * 8000))
        s1 = min(len(samples), int(t1 * 8000))
        seg = samples[s0:s1]
        if seg:
            acc = sum((v / 32768.0) ** 2 for v in seg)
            rms = math.sqrt(acc / len(seg))
        else:
            rms = 0.0
        out.append(20.0 * math.log10(max(rms, 1e-7)))
    return out


def _count_cc_errors(ts_bytes: bytes) -> int:
    last_cc = {}
    errs = 0
    for off in range(0, len(ts_bytes) - 187, 188):
        pkt = ts_bytes[off : off + 188]
        if pkt[0] != 0x47:
            continue
        pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
        if pid == 0x1FFF:
            continue
        afc = (pkt[3] >> 4) & 3
        cc = pkt[3] & 0x0F
        if afc in (1, 3):
            if pid in last_cc and ((last_cc[pid] + 1) & 0x0F) != cc:
                errs += 1
            last_cc[pid] = cc
    return errs


class TestChannelMatching(unittest.TestCase):
    def test_hk_channels_match_and_radio_excluded(self):
        tags = [
            {"id": "tag-hk", "name": "香港地面"},
            {"id": "tag-net", "name": "网络源"},
            {"id": "tag-radio", "name": "电台广播"},
            {"id": "tag-gd", "name": "江门有线"},
        ]
        cfg = anthem_guard.AnthemConfig()
        self.assertTrue(anthem_guard.should_guard_channel({"name": "港台電視 31", "tags": ["tag-hk"]}, tags, cfg))
        self.assertTrue(anthem_guard.should_guard_channel({"name": "*HOY 77", "tags": ["tag-hk"]}, tags, cfg))
        self.assertTrue(anthem_guard.should_guard_channel({"name": "ViuTV", "tags": ["tag-hk"]}, tags, cfg))
        self.assertTrue(anthem_guard.should_guard_channel({"name": "Now新聞台", "tags": ["tag-net"]}, tags, cfg))
        self.assertTrue(anthem_guard.should_guard_channel({"name": "翡翠台(高清)", "tags": ["tag-gd"]}, tags, cfg))
        self.assertTrue(anthem_guard.should_guard_channel({"name": "明珠台(高清)", "tags": ["tag-gd"]}, tags, cfg))
        self.assertFalse(anthem_guard.should_guard_channel({"name": "CCTV-1综合(高清)", "tags": ["tag-gd"]}, tags, cfg))
        self.assertFalse(anthem_guard.should_guard_channel({"name": "香港電台第一台", "tags": ["tag-radio", "tag-net"]}, tags, cfg))

    def test_visual_defaults_enabled(self):
        cfg = anthem_guard.AnthemConfig()
        self.assertTrue(cfg.enabled)
        self.assertTrue(cfg.visual_enabled)
        self.assertTrue(cfg.visual_intro_enabled)
        self.assertEqual(cfg.lookahead_sec, 1.0)
        self.assertTrue(cfg.raw_ts_enabled)

    def test_server_hooks_present(self):
        with open(os.path.join(ROOT, "server.py"), "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("import anthem_guard", src)
        self.assertIn("anthem_guard.create_for_channel(", src)
        self.assertIn("'anthem_mute': guard.status() if guard else None", src)


class TestMultiCodecTsMuter(unittest.TestCase):
    def _verify_codec(self, name: str, codec_args: list, expected_codec: str, channels: int = 2):
        if not shutil.which(FFMPEG) and not os.path.isfile(FFMPEG):
            self.skipTest("ffmpeg not available")
        with tempfile.TemporaryDirectory() as td:
            src_ts = os.path.join(td, f"{name}_in.ts")
            out_ts = os.path.join(td, f"{name}_out.ts")
            _make_tone_ts(src_ts, codec_args, duration=6.0, freq=520, channels=channels)

            bank = anthem_guard.SilentFrameBank(FFMPEG)
            muter = anthem_guard.TsAudioMuter(bank)
            with open(src_ts, "rb") as f:
                raw = f.read()
            out = bytearray()
            for off in range(0, len(raw) - 187, 188):
                pkt = raw[off : off + 188]
                muted = 2.0 <= muter.media_time_sec <= 4.0
                muter.process_packet(pkt, muted=muted, out=out)
            muter.flush(out)

            codecs_found = [st.codec for st in muter.audio_tracks.values()]
            self.assertIn(expected_codec, codecs_found, f"{name}: got {codecs_found}")
            if channels == 6:
                self.assertEqual(list(muter.audio_tracks.values())[0].channels, 6)
            self.assertEqual(_count_cc_errors(bytes(out)), 0, f"{name}: non-zero cc errors")

            with open(out_ts, "wb") as f:
                f.write(out)

            db_pre, db_mid, db_post = _decode_pcm_rms_windows(out_ts, [(0.4, 1.6), (2.4, 3.6), (4.4, 5.6)])
            self.assertGreater(db_pre, -30.0, f"{name}: pre-mute too quiet ({db_pre:.1f} dB)")
            self.assertLess(db_mid, -55.0, f"{name}: muted section leaked audio ({db_mid:.1f} dB)")
            self.assertGreater(db_post, -30.0, f"{name}: post-mute failed to recover ({db_post:.1f} dB)")

    def test_adts_aac(self):
        self._verify_codec("adts_aac", ["-c:a", "aac", "-b:a", "128k", "-ac", "2"], "aac_adts")

    def test_latm_aac(self):
        self._verify_codec(
            "latm_aac",
            ["-c:a", "aac", "-b:a", "128k", "-ac", "2", "-mpegts_flags", "+latm"],
            "aac_latm",
        )

    def test_ac3_stereo(self):
        self._verify_codec("ac3_20", ["-c:a", "ac3", "-b:a", "192k", "-ac", "2"], "ac3")

    def test_ac3_51(self):
        self._verify_codec("ac3_51", ["-c:a", "ac3", "-b:a", "384k"], "ac3", channels=6)

    def test_eac3_stereo(self):
        self._verify_codec("eac3_20", ["-c:a", "eac3", "-b:a", "192k", "-ac", "2"], "eac3")

    def test_mp2_stereo(self):
        self._verify_codec("mp2_20", ["-c:a", "mp2", "-b:a", "192k", "-ac", "2"], "mp2")


@unittest.skipIf(anthem_guard.np is None, "numpy not installed")
class TestEndToEndFingerprintGuard(unittest.TestCase):
    def test_bundled_fingerprint_has_unified_visual_templates(self):
        fp_path = os.path.join(ROOT, "anthem_fp.npz")
        self.assertTrue(os.path.isfile(fp_path), "bundled anthem_fp.npz missing")
        det = anthem_guard.AnthemDetector(fp_path)
        self.assertTrue(det.has_intro_visual)
        self.assertTrue(det.has_end_visual)
        self.assertGreater(det.audio_bank.shape[0], 100)

    def test_visual_intro_mute_and_end_card_next_frame_unmute(self):
        np = anthem_guard.np
        fp_path = os.path.join(ROOT, "anthem_fp.npz")
        det = anthem_guard.AnthemDetector(fp_path)
        cfg = anthem_guard.AnthemConfig(enabled=True, fp_path=fp_path, lookahead_sec=1.0, visual_enabled=True, visual_intro_enabled=True)
        # Create guard without spawning sidecar FFmpeg by testing state machine directly
        guard = object.__new__(anthem_guard.AnthemGuard)
        guard.detector = det
        guard.config = cfg
        guard.visual_active = True
        import threading, collections
        guard._trace_lock = threading.Lock()
        guard._aud_trace = collections.deque()
        guard._vis_trace = collections.deque()
        guard._muted = False
        guard._mute_reason = ""
        guard._mute_start_t = 0.0
        guard._seen_end_card = False
        guard._max_pos_sec = 0.0
        guard._last_aud_hit_t = -999.0
        guard._cooldown_until_t = -999.0

        self.assertFalse(guard._evaluate_mute(1.0))
        guard._vis_trace.append((10.0, True, False))
        self.assertTrue(guard._evaluate_mute(10.0))
        self.assertEqual(guard._mute_reason, "visual_intro")
        guard._vis_trace.append((55.0, False, True))
        self.assertTrue(guard._evaluate_mute(55.0))
        self.assertTrue(guard._seen_end_card)
        guard._vis_trace.append((55.25, False, False))
        self.assertFalse(guard._evaluate_mute(55.25))

    def test_end_to_end_audio_fp_mute_and_unmute(self):
        if not _has_lavfi():
            self.skipTest("ffmpeg lavfi device required for synthetic anthem clip")
        np = anthem_guard.np
        import build_anthem_fp
        with tempfile.TemporaryDirectory() as td:
            anthem_wav = os.path.join(td, "anthem.wav")
            program_ts = os.path.join(td, "program.ts")
            out_ts = os.path.join(td, "program_muted.ts")
            fp_path = os.path.join(td, "anthem_fp.npz")

            sr = 48000
            t_ant = np.arange(sr * 12, dtype=np.float32) / sr
            notes = [330, 440, 554, 659, 587, 494, 392, 523]
            sig_ant = np.zeros_like(t_ant)
            for idx, f0 in enumerate(notes):
                s0 = int(idx * 1.5 * sr)
                s1 = int((idx + 1) * 1.5 * sr)
                tt = t_ant[s0:s1]
                sig_ant[s0:s1] = (
                    0.35 * np.sin(2 * np.pi * f0 * tt)
                    + 0.25 * np.sin(2 * np.pi * (f0 * 1.5) * tt)
                    + 0.15 * np.sin(2 * np.pi * (f0 * 2.25) * tt)
                )

            ant_pcm = os.path.join(td, "anthem.s16")
            (np.clip(sig_ant, -1, 1) * 30000).astype("<i2").tofile(ant_pcm)
            subprocess.check_call([
                FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", ant_pcm, anthem_wav,
            ])

            bank, pos_sec = build_anthem_fp._extract_audio_patches(anthem_wav, 0.0, None, 15, FFMPEG)
            np.savez_compressed(
                fp_path,
                audio_bank=bank,
                audio_pos_sec=pos_sec,
                edition_names=np.asarray(["synth_test"]),
                patch_len=np.asarray(15, dtype=np.int32),
            )

            t_pre = np.arange(sr * 6, dtype=np.float32) / sr
            t_post = np.arange(sr * 8, dtype=np.float32) / sr
            full = np.concatenate([
                0.4 * np.sin(2 * np.pi * 220 * t_pre),
                sig_ant,
                0.4 * np.sin(2 * np.pi * 880 * t_post),
            ])
            full_pcm = os.path.join(td, "full.s16")
            (np.clip(full, -1, 1) * 30000).astype("<i2").tofile(full_pcm)

            subprocess.check_call([
                FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=black:s=320x180:r=25:d=26",
                "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", full_pcm,
                "-c:v", "libx264", "-preset", "ultrafast", "-g", "25", "-pix_fmt", "yuv420p",
                "-c:a", "ac3", "-b:a", "192k", "-ac", "2",
                "-f", "mpegts", program_ts,
            ])

            det = anthem_guard.AnthemDetector(fp_path)
            cfg = anthem_guard.AnthemConfig(
                enabled=True, fp_path=fp_path, lookahead_sec=3.0, visual_enabled=False,
                audio_threshold=0.80, audio_min_hits=2, finale_pos_sec=7.0, audio_end_silence_sec=1.5,
            )
            guard = anthem_guard.AnthemGuard(det, cfg, ffmpeg_bin=FFMPEG, label="e2e-ac3")
            out = bytearray()
            try:
                with open(program_ts, "rb") as f:
                    while True:
                        chunk = f.read(16384)
                        if not chunk:
                            break
                        time.sleep(0.015)
                        out.extend(guard.process(chunk))
                time.sleep(0.4)
                out.extend(guard.flush())
            finally:
                guard.close()

            self.assertEqual(_count_cc_errors(bytes(out)), 0)
            with open(out_ts, "wb") as f:
                f.write(out)

            db_pre, db_ant, db_post = _decode_pcm_rms_windows(out_ts, [(1.0, 5.0), (7.0, 16.0), (21.0, 25.0)])
            self.assertGreater(db_pre, -20.0, f"Pre-anthem was unexpectedly muted: {db_pre:.1f} dB")
            self.assertLess(db_ant, -50.0, f"Anthem was not muted: {db_ant:.1f} dB")
            self.assertGreater(db_post, -20.0, f"Post-anthem failed to unmute: {db_post:.1f} dB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
