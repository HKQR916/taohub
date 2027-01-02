"""
TaoHub National Anthem Audio-Mute Guard (HK TV Stations)
========================================================

Drop-in MPEG-TS stream guard for TaoHub (harbour-tv) that automatically mutes
the National Anthem (《義勇軍進行曲》) across all Hong Kong TV stations (TVB,
HOY TV, ViuTV, RTHK, Phoenix HK, Now News, etc.) and immediately restores audio
once the anthem ends.

Design highlights for TaoHub:
  1. Audio-fingerprint primary detection (8 kHz mono PCM, 24-band log-spectrum,
     0.20s hop, 3.0s sliding window, ~0.05 ms/hop) so all HK stations work
     regardless of differing intro graphics, plus optional visual end-card
     detection (ISD 《心連心》 blue-sky + flags card) for instant unmute.
  2. Multi-edition fingerprint bank support (`anthem_fp.npz`), backward-compatible
     with single-edition `.npz` files from `mytv-gd-switcher.py`.
  3. Broadcast multi-codec MPEG-TS audio muter: dynamically parses PAT/PMT
     (including multi-packet PMTs and DVB private descriptors 0x6A/0x7A) and
     replaces audio PES payloads in-place with codec-matched silent frames for:
       - ADTS AAC (0x0F)
       - LATM/LOAS AAC (0x11)
       - AC-3 Dolby Digital 2.0 / 5.1 (0x81 or 0x06 + DVB desc 0x6A)
       - E-AC-3 Dolby Digital Plus (0x87 or 0x06 + DVB desc 0x7A)
       - MPEG-1 / MPEG-2 Audio MP2 (0x03 / 0x04)
     Video, DVB subtitles, PCR, MHEG-5/DSM-CC, and continuity counters remain
     untouched and drift-free across both Web HLS (`Session.feed`) and external
     raw TS (`serve_raw_ts`) playback paths.
  4. Non-blocking sidecar FFmpeg analyzer: a failure or slowdown in the
     detector never stalls live playback.
  5. Graceful degradation: if disabled, if `numpy` is absent, or if
     `anthem_fp.npz` is missing, channels pass through untouched.
"""

from __future__ import annotations

import collections
import dataclasses
import logging
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Deque, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover - handled gracefully at runtime
    np = None  # type: ignore

log = logging.getLogger("taohub.anthem_guard")

# MPEG-TS constants
TS_PACKET_SIZE = 188
TS_SYNC_BYTE = 0x47
PTS_MOD = 1 << 33
PTS_HALF = 1 << 32

# Thumbnail dimensions for optional visual detector (matches existing anthem_fp.npz)
VISUAL_THUMB_W = 32
VISUAL_THUMB_H = 18
VISUAL_THUMB_BYTES = VISUAL_THUMB_W * VISUAL_THUMB_H * 3

# Default Hong Kong TV channel name patterns (case-insensitive)
DEFAULT_HK_CHANNEL_PATTERNS: Tuple[str, ...] = (
    r"翡翠台",
    r"明珠台",
    r"無綫新聞|无线新闻|tvb\s*news",
    r"tvb\s*plus|\bj2\b|\btvb\b",
    r"\bhoy\s*(?:tv|76|77|78|資訊|资讯|國際|国际)?\b",
    r"viutv",
    r"港台電視|港台电视|\brthk\b",
    r"鳳凰衛視香港|凤凰卫视香港|phoenix\s*hk",
    r"now\s*新聞|now\s*新闻|now\s*財經|now\s*财经|now\s*news",
)

# Pre-baked fallback silent 48kHz stereo ADTS AAC frame (1024 samples = 21.333ms)
FALLBACK_SILENT_ADTS_48K_STEREO = bytes.fromhex(
    "fff14c8003dffcde02004c61766336312e31392e31303100422008c11838"
)

# Frame durations in 90 kHz ticks at 48 kHz (scaled dynamically for other sample rates)
CODEC_SAMPLES_PER_FRAME: Dict[str, int] = {
    "aac_adts": 1024,
    "aac_latm": 1024,
    "ac3": 1536,
    "eac3": 1536,
    "mp2": 1152,
}

# Known video stream_types for media clock anchoring
VIDEO_STREAM_TYPES = {0x01, 0x02, 0x10, 0x1B, 0x24, 0x42, 0xD2}

# Sample rate lookup tables
ADTS_SAMPLE_RATES = (
    96000, 88200, 64000, 48000, 44100, 32000,
    24000, 22050, 16000, 12000, 11025, 8000, 7350,
)
AC3_SAMPLE_RATES = (48000, 44100, 32000, 48000)
AC3_ACMOD_CHANNELS = (2, 1, 2, 3, 3, 4, 4, 5)
MP2_SAMPLE_RATES_V1 = (44100, 48000, 32000, 48000)
MP2_SAMPLE_RATES_V2 = (22050, 24000, 16000, 24000)


# ---------------------------------------------------------------------------
# Configuration & Channel Matching
# ---------------------------------------------------------------------------

def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_float(name: str, default: float, lo: float = 0.0, hi: float = 300.0) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        v = float(raw.strip())
    except ValueError:
        return default
    return max(lo, min(hi, v))


def _env_int(name: str, default: int, lo: int = 1, hi: int = 100) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        v = int(raw.strip())
    except ValueError:
        return default
    return max(lo, min(hi, v))


def _env_list(name: str, default: Sequence[str]) -> Tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None:
        return tuple(default)
    items = [x.strip() for x in raw.split(",") if x.strip()]
    return tuple(items)


def _default_fp_path() -> str:
    data_dir = os.getenv("DATA_DIR", "/data").strip() or "/data"
    override = os.path.join(data_dir, "anthem_fp.npz")
    if os.path.isfile(override):
        return override
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "anthem_fp.npz")


@dataclasses.dataclass(frozen=True)
class AnthemConfig:
    """Runtime configuration for TaoHub anthem muting (env-driven or UI-injected)."""

    enabled: bool = True
    fp_path: str = dataclasses.field(default_factory=_default_fp_path)
    # TVH tag names that automatically opt-in to anthem guarding
    tags: Tuple[str, ...] = ("香港地面",)
    # Additional regex patterns matched against channel name
    channel_patterns: Tuple[str, ...] = DEFAULT_HK_CHANNEL_PATTERNS
    # Regex patterns explicitly excluded (e.g. radio or non-HK relays inside a tag)
    exclude_patterns: Tuple[str, ...] = (r"电台|電台|radio|\bfm\s*\d",)
    # Lookahead buffer in seconds: 1.0s is enough for zero-leak when unified HK
    # visual intro (fig-1) is enabled, keeping channel zapping snappy.
    lookahead_sec: float = 1.0
    # Unified HK ISD 《心連心》 visual detector (4fps 32x18) enabled by default:
    # fig-1 intro -> instant mute ON, fig-2 end card -> exact next-frame mute OFF.
    visual_enabled: bool = True
    visual_intro_enabled: bool = True
    # Audio fingerprint cosine similarity threshold & consecutive/window hit count
    audio_threshold: float = 0.78
    audio_min_hits: int = 2
    # Maximum single mute duration safety ceiling (seconds)
    max_mute_sec: float = 62.0
    # Unmute after reaching near end of anthem (pos >= finale_pos_sec) and audio stops matching
    finale_pos_sec: float = 38.0
    audio_end_silence_sec: float = 2.8
    # Unmute if mid-song match disappears unexpectedly (e.g. channel cut / false trigger)
    audio_lost_sec: float = 6.5
    # Cooldown after unmute before allowing another mute trigger (seconds)
    cooldown_sec: float = 5.0
    # Also guard TaoHub external player raw TS endpoint (`serve_raw_ts`)
    raw_ts_enabled: bool = True
    # Guard audio-only streams too
    audio_mode_enabled: bool = True
    # Verbose debug logging
    debug: bool = False

    @classmethod
    def from_env(cls, overrides: Optional[Dict[str, Any]] = None) -> "AnthemConfig":
        cfg = cls(
            enabled=_env_bool("ANTHEM_MUTE_ENABLED", True),
            fp_path=os.getenv("ANTHEM_MUTE_FP_PATH", "").strip() or _default_fp_path(),
            tags=_env_list("ANTHEM_MUTE_TAGS", ("香港地面",)),
            channel_patterns=_env_list("ANTHEM_MUTE_CHANNELS", DEFAULT_HK_CHANNEL_PATTERNS),
            exclude_patterns=_env_list("ANTHEM_MUTE_EXCLUDE_CHANNELS", (r"电台|電台|radio|\bfm\s*\d",)),
            lookahead_sec=_env_float("ANTHEM_MUTE_LOOKAHEAD_SEC", 1.0, lo=0.0, hi=10.0),
            visual_enabled=_env_bool("ANTHEM_MUTE_VISUAL", True),
            visual_intro_enabled=_env_bool("ANTHEM_MUTE_VISUAL_INTRO", True),
            audio_threshold=_env_float("ANTHEM_MUTE_AUDIO_THRESHOLD", 0.78, lo=0.50, hi=0.99),
            audio_min_hits=_env_int("ANTHEM_MUTE_AUDIO_HITS", 2, lo=1, hi=10),
            max_mute_sec=_env_float("ANTHEM_MUTE_MAX_SEC", 62.0, lo=15.0, hi=180.0),
            finale_pos_sec=_env_float("ANTHEM_MUTE_FINALE_POS_SEC", 38.0, lo=20.0, hi=60.0),
            audio_end_silence_sec=_env_float("ANTHEM_MUTE_AUDIO_END_SEC", 2.8, lo=0.6, hi=15.0),
            audio_lost_sec=_env_float("ANTHEM_MUTE_AUDIO_LOST_SEC", 6.5, lo=2.0, hi=30.0),
            cooldown_sec=_env_float("ANTHEM_MUTE_COOLDOWN_SEC", 5.0, lo=0.0, hi=30.0),
            raw_ts_enabled=_env_bool("ANTHEM_MUTE_RAW_TS", True),
            audio_mode_enabled=_env_bool("ANTHEM_MUTE_AUDIO_MODE", True),
            debug=_env_bool("ANTHEM_MUTE_DEBUG", False),
        )
        if overrides:
            valid = {f.name for f in dataclasses.fields(cls)}
            filtered = {k: v for k, v in overrides.items() if k in valid}
            cfg = dataclasses.replace(cfg, **filtered)
        return cfg


def should_guard_channel(
    channel_info: Optional[Dict[str, Any]],
    tag_items: Optional[Sequence[Dict[str, Any]]] = None,
    config: Optional[AnthemConfig] = None,
) -> bool:
    """
    Decide whether a TaoHub channel dictionary should be guarded.

    `channel_info` matches TaoHub's `channels()` entry schema:
        {'id': '...', 'name': '翡翠台', 'number': 481, 'tags': ['<tag_uuid>', ...]}
    `tag_items` matches TaoHub's `channel_tags()` schema:
        [{'id': '<tag_uuid>', 'name': '香港地面'}, ...]
    """
    cfg = config or AnthemConfig.from_env()
    if not cfg.enabled or not channel_info:
        return False

    name = str(channel_info.get("name") or "").strip()
    tag_map: Dict[str, str] = {}
    if tag_items:
        for item in tag_items:
            tid = str(item.get("id") or "")
            tname = str(item.get("name") or "")
            if tid:
                tag_map[tid] = tname

    ch_tag_names = [
        tag_map.get(str(tid), str(tid)).strip()
        for tid in (channel_info.get("tags") or ())
    ]
    combined_for_exclude = f"{name} {' '.join(ch_tag_names)}"
    for pat in cfg.exclude_patterns:
        try:
            if re.search(pat, combined_for_exclude, re.IGNORECASE):
                return False
        except re.error:
            if pat.lower() in combined_for_exclude.lower():
                return False

    # 1. Exact/case-insensitive TVH tag match (e.g. "香港地面")
    wanted_tags = {t.casefold() for t in cfg.tags if t}
    if wanted_tags and any(tn.casefold() in wanted_tags for tn in ch_tag_names):
        return True

    # 2. Channel name regex/keyword match
    for pat in cfg.channel_patterns:
        try:
            if re.search(pat, name, re.IGNORECASE):
                return True
        except re.error:
            if pat.lower() in name.lower():
                return True

    return False


# ---------------------------------------------------------------------------
# Multi-Edition Audio + Optional Visual Fingerprint Detector
# ---------------------------------------------------------------------------

class AnthemDetector:
    """
    Full-song audio fingerprint + optional visual card detector for 《義勇軍進行曲》.

    Supports both:
      - Legacy single-edition `anthem_fp.npz` (keys: `audio_bank`, `patch_len`,
        optional `intro_rgb`, `end_rgb`, `end_chroma`, `end_mask`).
      - Multi-edition `anthem_fp.npz` (additional optional keys:
        `audio_pos_sec` [N], `audio_edition_idx` [N], `edition_names` [E],
        `end_cards_rgb` [K, ...], `end_cards_chroma` [K, ...]).
    """

    SR = 8000
    HOP = 1600      # 0.20s
    NFFT = 2048     # 0.256s

    def __init__(self, npz_path: str):
        if np is None:
            raise RuntimeError("numpy is required for AnthemDetector")
        if not os.path.isfile(npz_path):
            raise FileNotFoundError(f"Anthem fingerprint file not found: {npz_path}")

        d = np.load(npz_path, allow_pickle=False)
        self.npz_path = npz_path
        self.audio_bank = np.asarray(d["audio_bank"], dtype=np.float32)
        if self.audio_bank.ndim != 2 or self.audio_bank.shape[0] == 0:
            raise ValueError(f"Invalid audio_bank shape in {npz_path}: {self.audio_bank.shape}")
        # Ensure rows are unit-normalized for cosine dot product
        norms = np.linalg.norm(self.audio_bank, axis=1, keepdims=True)
        self.audio_bank = self.audio_bank / np.maximum(norms, 1e-6)

        self.patch_len = int(d["patch_len"])
        if "audio_pos_sec" in d:
            self.audio_pos_sec = np.asarray(d["audio_pos_sec"], dtype=np.float32)
        else:
            # Backward-compatible with legacy single-edition bank (0.20s per row)
            self.audio_pos_sec = np.arange(self.audio_bank.shape[0], dtype=np.float32) * 0.20

        if "edition_names" in d:
            self.edition_names = [str(x) for x in d["edition_names"].tolist()]
        else:
            self.edition_names = ["default"]

        # Optional visual templates (TVB fig-1 intro & ISD 《心連心》 fig-2 end card)
        self.has_intro_visual = "intro_rgb" in d
        self.intro_rgb = np.asarray(d["intro_rgb"], dtype=np.float32) if self.has_intro_visual else None

        self.has_end_visual = ("end_rgb" in d and "end_chroma" in d)
        self.end_rgb = np.asarray(d["end_rgb"], dtype=np.float32) if self.has_end_visual else None
        self.end_chroma = np.asarray(d["end_chroma"], dtype=np.float32) if self.has_end_visual else None
        if "end_mask" in d:
            self.end_mask = np.asarray(d["end_mask"], dtype=bool)
        else:
            self.end_mask = np.ones((VISUAL_THUMB_H, VISUAL_THUMB_W), dtype=bool)

        # Precompute Hann window and 24-band log-spaced frequency masks (200..3600 Hz)
        self.win = np.hanning(self.NFFT).astype(np.float32)
        freqs = np.fft.rfftfreq(self.NFFT, 1.0 / self.SR)
        edges = np.geomspace(200.0, 3600.0, 25)
        self.band_masks = []
        for b_i in range(24):
            m = (freqs >= edges[b_i]) & (freqs < edges[b_i + 1])
            if not m.any():
                idx = int(np.argmin(np.abs(freqs - 0.5 * (edges[b_i] + edges[b_i + 1]))))
                m[idx] = True
            self.band_masks.append(m)

    def extract_band_frame(self, pcm_2048: Any) -> Any:
        seg = pcm_2048 * self.win
        mag = np.abs(np.fft.rfft(seg)) ** 2
        out = np.empty(24, dtype=np.float32)
        for b_i, m in enumerate(self.band_masks):
            out[b_i] = np.log1p(float(mag[m].mean()))
        return out

    def score_spec_window(self, spec_ring: Deque[Any]) -> Tuple[float, float]:
        if len(spec_ring) < self.patch_len:
            return 0.0, 0.0
        mat = np.stack(list(spec_ring)[-self.patch_len:], axis=0).ravel()
        v = mat - mat.mean()
        vn = float(np.linalg.norm(v))
        if vn <= 1e-3:
            return 0.0, 0.0
        dots = self.audio_bank @ (v / vn)
        best_idx = int(np.argmax(dots))
        return float(dots[best_idx]), float(self.audio_pos_sec[best_idx])

    def score_frame(self, thumb_bytes: bytes, check_intro: bool = False) -> Tuple[bool, bool, float, float]:
        if len(thumb_bytes) != VISUAL_THUMB_BYTES:
            return False, False, 0.0, 0.0
        f = np.frombuffer(thumb_bytes, dtype=np.uint8).reshape(VISUAL_THUMB_H, VISUAL_THUMB_W, 3).astype(np.float32)

        is_intro = False
        incc = 0.0
        if check_intro and self.has_intro_visual and self.intro_rgb is not None:
            fv = f.ravel()
            fv = fv - fv.mean()
            fnorm = float(np.linalg.norm(fv)) + 1e-6
            incc = float(np.dot(fv, self.intro_rgb) / fnorm)
            luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
            is_intro = (
                incc >= 0.72
                and float(luma[:, :17].mean()) < 28.0
                and float(luma[:, 21:].mean()) < 35.0
                and float(luma[:14, 17:21].max(axis=1).mean()) > 90.0
            )

        is_end = False
        encc = 0.0
        if self.has_end_visual and self.end_rgb is not None and self.end_chroma is not None:
            fm = f[self.end_mask]
            efv = fm.ravel()
            efv = efv - efv.mean()
            encc = float(np.dot(efv, self.end_rgb) / (float(np.linalg.norm(efv)) + 1e-6))
            mr, mg, mb = fm[:, 0], fm[:, 1], fm[:, 2]
            fc = np.concatenate([
                (mb - mr) - (mb - mr).mean(),
                (mg - 0.5 * (mr + mb)) - (mg - 0.5 * (mr + mb)).mean(),
                (mr - mg) - (mr - mg).mean(),
            ])
            cncc = float(np.dot(fc, self.end_chroma) / (float(np.linalg.norm(fc)) + 1e-6))
            rr, gg, bb = f[:, :, 0], f[:, :, 1], f[:, :, 2]
            blue_sky = float(((bb - rr >= 40.0) & (bb >= 100.0))[self.end_mask].mean())
            red_flag = float(((rr - gg >= 50.0) & (rr - bb >= 50.0) & (rr >= 120.0))[:11, 7:24].mean())
            is_end = (encc >= 0.72 and cncc >= 0.65 and blue_sky >= 0.55 and red_flag >= 0.06)

        return is_intro, is_end, incc, encc


_DETECTOR_LOCK = threading.Lock()
_DETECTOR_CACHE: Dict[str, Tuple[float, AnthemDetector]] = {}
_WARNED_MISSING: set = set()


def get_shared_detector(fp_path: str) -> Optional[AnthemDetector]:
    """Load and cache AnthemDetector per process, hot-reloading if `anthem_fp.npz` mtime changes."""
    if np is None:
        if "numpy" not in _WARNED_MISSING:
            _WARNED_MISSING.add("numpy")
            log.warning("AnthemGuard disabled: numpy is not installed in this Python environment.")
        return None
    if not fp_path or not os.path.isfile(fp_path):
        if fp_path not in _WARNED_MISSING:
            _WARNED_MISSING.add(fp_path)
            log.warning("AnthemGuard disabled: fingerprint file not found at %s", fp_path)
        return None

    try:
        mtime = os.path.getmtime(fp_path)
    except OSError:
        return None

    with _DETECTOR_LOCK:
        cached = _DETECTOR_CACHE.get(fp_path)
        if cached and cached[0] == mtime:
            return cached[1]
        try:
            det = AnthemDetector(fp_path)
        except Exception as exc:
            log.error("Failed to load anthem fingerprint %s: %s", fp_path, exc)
            return None
        _DETECTOR_CACHE[fp_path] = (mtime, det)
        log.info(
            "Loaded anthem fingerprint %s (patches=%d, patch_len=%d, editions=%s, visual_end=%s)",
            fp_path,
            det.audio_bank.shape[0],
            det.patch_len,
            ",".join(det.edition_names),
            det.has_end_visual,
        )
        return det


# ---------------------------------------------------------------------------
# Multi-Codec Silent Audio Frame Bank (ADTS / LATM / AC-3 / E-AC-3 / MP2)
# ---------------------------------------------------------------------------

def _channel_layout_for_count(channels: int) -> str:
    if channels <= 1:
        return "mono"
    if channels == 2:
        return "stereo"
    if channels == 6:
        return "5.1"
    if channels == 3:
        return "3.0"
    if channels == 4:
        return "quad"
    if channels == 5:
        return "5.0"
    return "stereo"


def _extract_first_frame(codec: str, raw: bytes) -> Optional[bytes]:
    """Extract a single complete, self-contained audio frame from FFmpeg elementary stream output."""
    n = len(raw)
    if n < 8:
        return None

    if codec == "aac_adts":
        for i in range(n - 7):
            if raw[i] == 0xFF and (raw[i + 1] & 0xF0) == 0xF0:
                flen = ((raw[i + 3] & 0x03) << 11) | (raw[i + 4] << 3) | ((raw[i + 5] & 0xE0) >> 5)
                if 7 <= flen <= n - i:
                    return raw[i : i + flen]
        return None

    if codec == "aac_latm":
        # LOAS syncword: 11 bits 0x2B7 -> 0x56 0xE0..0xFF, followed by 13-bit audioMuxLengthBytes
        for i in range(n - 4):
            if raw[i] == 0x56 and (raw[i + 1] & 0xE0) == 0xE0:
                plen = ((raw[i + 1] & 0x1F) << 8) | raw[i + 2]
                total = 3 + plen
                if plen > 0 and total <= n - i:
                    return raw[i : i + total]
        return None

    if codec == "ac3":
        # Find two consecutive 0x0B77 syncwords to get exact frame size
        first = raw.find(b"\x0b\x77")
        if first < 0:
            return None
        second = raw.find(b"\x0b\x77", first + 16)
        if second > first:
            return raw[first:second]
        return raw[first:]

    if codec == "eac3":
        first = raw.find(b"\x0b\x77")
        if first < 0 or first + 4 > n:
            return None
        frmsiz = ((raw[first + 2] & 0x07) << 8) | raw[first + 3]
        flen = (frmsiz + 1) * 2
        if 8 <= flen <= n - first:
            return raw[first : first + flen]
        second = raw.find(b"\x0b\x77", first + 16)
        if second > first:
            return raw[first:second]
        return raw[first:]

    if codec == "mp2":
        # MPEG-1/2 Layer II: find first valid sync (0xFFFx / 0xFFEx) and next identical header
        for i in range(n - 4):
            if raw[i] == 0xFF and (raw[i + 1] & 0xE0) == 0xE0:
                hdr2 = raw[i : i + 3]
                nxt = raw.find(hdr2, i + 24)
                if nxt > i:
                    return raw[i:nxt]
        return None

    return None


class SilentFrameBank:
    """Thread-safe cache of valid silent audio frames generated by FFmpeg per codec/rate/channels."""

    def __init__(self, ffmpeg_bin: str = "ffmpeg"):
        self.ffmpeg_bin = ffmpeg_bin
        self._lock = threading.Lock()
        self._cache: Dict[Tuple[str, int, int], bytes] = {
            ("aac_adts", 48000, 2): FALLBACK_SILENT_ADTS_48K_STEREO,
        }

    def get_frame(self, codec: str, sample_rate: int = 48000, channels: int = 2) -> Optional[bytes]:
        sr = sample_rate if sample_rate in (48000, 44100, 32000, 24000, 22050, 16000) else 48000
        ch = channels if 1 <= channels <= 6 else 2
        key = (codec, sr, ch)
        with self._lock:
            hit = self._cache.get(key)
            if hit is not None:
                return hit

        frame = self._generate(codec, sr, ch)
        with self._lock:
            if frame:
                self._cache[key] = frame
                return frame
            # Fallback to 48kHz stereo of same codec if unusual params failed
            if (sr, ch) != (48000, 2):
                fb = self._cache.get((codec, 48000, 2))
                if fb is None:
                    fb = self._generate(codec, 48000, 2)
                    if fb:
                        self._cache[(codec, 48000, 2)] = fb
                return fb
        return None

    def _generate(self, codec: str, sample_rate: int, channels: int) -> Optional[bytes]:
        mp2_channels = 1 if (codec == "mp2" and channels == 1) else (2 if codec == "mp2" else channels)
        if codec == "aac_adts":
            enc = ["-c:a", "aac", "-b:a", "128k", "-f", "adts"]
        elif codec == "aac_latm":
            enc = ["-c:a", "aac", "-b:a", "128k", "-smc-interval", "1", "-f", "latm"]
        elif codec == "ac3":
            br = "384k" if channels >= 5 else "192k"
            enc = ["-c:a", "ac3", "-b:a", br, "-f", "ac3"]
        elif codec == "eac3":
            br = "384k" if channels >= 5 else "192k"
            enc = ["-c:a", "eac3", "-b:a", br, "-f", "eac3"]
        elif codec == "mp2":
            # MP2 supports max 2 channels
            enc = ["-c:a", "mp2", "-b:a", "192k", "-f", "mp2"]
        else:
            return None

        # Use raw zero PCM on stdin instead of `-f lavfi -i anullsrc` so minimal
        # FFmpeg builds without the `lavfi` device (including TaoHub's custom build) work.
        silent_pcm = bytes(int(sample_rate * 0.18) * mp2_channels * 2)
        cmd = [
            self.ffmpeg_bin,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "s16le",
            "-ar",
            str(sample_rate),
            "-ac",
            str(mp2_channels),
            "-i",
            "pipe:0",
            *enc,
            "pipe:1",
        ]
        try:
            raw = subprocess.check_output(cmd, input=silent_pcm, stderr=subprocess.PIPE, timeout=8)
        except Exception as exc:
            log.warning("SilentFrameBank failed to generate %s (%dHz, %dch): %s", codec, sample_rate, channels, exc)
            return None

        frame = _extract_first_frame(codec, raw)
        if not frame:
            log.warning("SilentFrameBank could not extract frame for %s (%dHz, %dch)", codec, sample_rate, channels)
        return frame


_FRAME_BANKS_LOCK = threading.Lock()
_FRAME_BANKS: Dict[str, SilentFrameBank] = {}


def get_silent_frame_bank(ffmpeg_bin: str = "ffmpeg") -> SilentFrameBank:
    with _FRAME_BANKS_LOCK:
        bank = _FRAME_BANKS.get(ffmpeg_bin)
        if bank is None:
            bank = SilentFrameBank(ffmpeg_bin)
            _FRAME_BANKS[ffmpeg_bin] = bank
        return bank


# ---------------------------------------------------------------------------
# MPEG-TS Parsing & Per-Codec Audio PES Muter
# ---------------------------------------------------------------------------

def _ts_payload(pkt: bytes) -> Tuple[int, int, bytes]:
    """Return (pid, pusi, payload_bytes) for a 188-byte TS packet."""
    pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
    pusi = (pkt[1] >> 6) & 1
    afc = (pkt[3] >> 4) & 0x03
    if afc == 0 or afc == 2:
        return pid, pusi, b""
    off = 4
    if afc == 3:
        afl = pkt[4]
        off = 5 + afl
    if off >= TS_PACKET_SIZE:
        return pid, pusi, b""
    return pid, pusi, pkt[off:]


def _parse_pes_header(payload: bytes) -> Tuple[Optional[int], Optional[int], bytes]:
    """Return (stream_id, pts_90k, es_bytes_in_first_packet) from a PUSI TS payload."""
    if len(payload) < 9 or payload[0:3] != b"\x00\x00\x01":
        return None, None, b""
    stream_id = payload[3]
    flags2 = payload[7]
    hdr_len = payload[8]
    pts: Optional[int] = None
    if (flags2 & 0x80) and len(payload) >= 14:
        b0, b1, b2, b3, b4 = payload[9], payload[10], payload[11], payload[12], payload[13]
        pts = (
            ((b0 & 0x0E) << 29)
            | (b1 << 22)
            | ((b2 & 0xFE) << 14)
            | (b3 << 7)
            | ((b4 & 0xFE) >> 1)
        )
    es_start = 9 + hdr_len
    return stream_id, pts, payload[es_start:] if es_start < len(payload) else b""


def _probe_audio_es_params(codec: str, es: bytes) -> Optional[Tuple[int, int]]:
    """Inspect elementary stream bytes to detect (sample_rate, channels) without FFmpeg."""
    if not es or len(es) < 7:
        return None

    if codec == "aac_adts":
        idx = es.find(b"\xff")
        while 0 <= idx <= len(es) - 7:
            if (es[idx + 1] & 0xF0) == 0xF0:
                sr_idx = (es[idx + 2] >> 2) & 0x0F
                ch_cfg = ((es[idx + 2] & 0x01) << 2) | ((es[idx + 3] >> 6) & 0x03)
                if sr_idx < len(ADTS_SAMPLE_RATES) and ch_cfg > 0:
                    ch = 6 if ch_cfg == 7 else ch_cfg
                    return ADTS_SAMPLE_RATES[sr_idx], ch
            idx = es.find(b"\xff", idx + 1)
        return None

    if codec == "ac3":
        idx = es.find(b"\x0b\x77")
        if 0 <= idx <= len(es) - 8:
            fscod = (es[idx + 4] >> 6) & 0x03
            bsid = (es[idx + 5] >> 3) & 0x1F
            if bsid <= 10:
                sr = AC3_SAMPLE_RATES[fscod]
                acmod = (es[idx + 6] >> 5) & 0x07
                # Bitstream offset inside byte idx+6..idx+7 after 3-bit acmod
                bits = (es[idx + 6] << 8) | es[idx + 7]
                shift = 13  # next bit index from MSB (15..0)
                if (acmod & 1) and acmod != 1:
                    shift -= 2
                if acmod & 4:
                    shift -= 2
                if acmod == 2:
                    shift -= 2
                lfeon = (bits >> (shift - 1)) & 1 if shift >= 1 else 0
                ch = AC3_ACMOD_CHANNELS[acmod] + lfeon
                return sr, ch
        return None

    if codec == "eac3":
        idx = es.find(b"\x0b\x77")
        if 0 <= idx <= len(es) - 6:
            fscod = (es[idx + 4] >> 6) & 0x03
            sr = AC3_SAMPLE_RATES[fscod] if fscod < 3 else 48000
            acmod = (es[idx + 4] >> 1) & 0x07
            lfeon = es[idx + 4] & 0x01
            ch = AC3_ACMOD_CHANNELS[acmod] + lfeon
            return sr, ch
        return None

    if codec == "mp2":
        for i in range(min(len(es) - 4, 64)):
            if es[i] == 0xFF and (es[i + 1] & 0xE0) == 0xE0:
                ver = (es[i + 1] >> 3) & 0x03
                sr_idx = (es[i + 2] >> 2) & 0x03
                mode = (es[i + 3] >> 6) & 0x03
                sr = MP2_SAMPLE_RATES_V1[sr_idx] if ver == 3 else MP2_SAMPLE_RATES_V2[sr_idx]
                ch = 1 if mode == 3 else 2
                return sr, ch
        return None

    if codec == "aac_latm":
        return 48000, 2

    return None


def _pack_audio_pes_ts(
    pid: int,
    stream_id: int,
    pts_90k: Optional[int],
    es_payload: bytes,
    cc_map: Dict[int, int],
) -> bytes:
    """Wrap an audio elementary payload into valid 188-byte MPEG-TS PES packets."""
    if pts_90k is not None:
        pts = pts_90k & (PTS_MOD - 1)
        pts_bytes = bytes([
            0x21 | (((pts >> 30) & 0x07) << 1),
            (pts >> 22) & 0xFF,
            0x01 | (((pts >> 15) & 0x7F) << 1),
            (pts >> 7) & 0xFF,
            0x01 | ((pts & 0x7F) << 1),
        ])
        pes_hdr_flags = b"\x80\x80\x05" + pts_bytes
    else:
        pes_hdr_flags = b"\x80\x00\x00"

    pes_len = len(pes_hdr_flags) + len(es_payload)
    if pes_len > 65535:
        pes_len = 0
    pes = b"\x00\x00\x01" + bytes([stream_id, (pes_len >> 8) & 0xFF, pes_len & 0xFF]) + pes_hdr_flags + es_payload

    out = bytearray()
    pos = 0
    first = True
    while pos < len(pes):
        rem = len(pes) - pos
        cc = cc_map.get(pid, 0) & 0x0F
        cc_map[pid] = (cc + 1) & 0x0F
        h1 = (0x40 if first else 0x00) | ((pid >> 8) & 0x1F)
        h2 = pid & 0xFF
        first = False
        if rem >= 184:
            out.extend((0x47, h1, h2, 0x10 | cc))
            out.extend(pes[pos : pos + 184])
            pos += 184
        else:
            pad = 184 - rem
            out.extend((0x47, h1, h2, 0x30 | cc))
            if pad == 1:
                out.append(0)
            else:
                out.append(pad - 1)
                out.append(0x00)
                if pad > 2:
                    out.extend(b"\xFF" * (pad - 2))
            out.extend(pes[pos:])
            pos = len(pes)
    return bytes(out)


def _rewrite_ts_cc(pkt: bytes, cc_map: Dict[int, int]) -> bytes:
    """Rewrite the 4-bit continuity counter of a single TS packet for seamless unmute transitions."""
    pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
    afc = (pkt[3] >> 4) & 0x03
    if afc in (1, 3):
        cc = cc_map.get(pid, pkt[3] & 0x0F) & 0x0F
        cc_map[pid] = (cc + 1) & 0x0F
        b = bytearray(pkt)
        b[3] = (b[3] & 0xF0) | cc
        return bytes(b)
    return pkt


@dataclasses.dataclass
class _AudioTrackState:
    pid: int
    codec: str
    sample_rate: int = 48000
    channels: int = 2
    probed: bool = False
    modified_ever: bool = False
    last_dur_90k: int = 0
    # One-PES lookahead per audio PID so we know exact (next_pts - cur_pts) when muting
    pending_packets: List[bytes] = dataclasses.field(default_factory=list)
    pending_stream_id: int = 0xC0
    pending_pts: Optional[int] = None
    pending_muted: bool = False


class TsAudioMuter:
    """
    Stateful MPEG-TS filter that discovers all audio PIDs from PAT/PMT and
    replaces audio PES packets with codec-matched silent frames whenever
    `muted=True`, preserving video/subtitles/PCR/PTS/CC seamlessly.
    """

    def __init__(self, frame_bank: SilentFrameBank):
        self.frame_bank = frame_bank
        self.pmt_pid: Optional[int] = None
        self.pcr_pid: Optional[int] = None
        self.video_pids: set = set()
        self.audio_tracks: Dict[int, _AudioTrackState] = {}
        self.cc_map: Dict[int, int] = {}

        # Multi-packet PSI assembly buffer for PMT
        self._pmt_buf = bytearray()
        self._pmt_expected_len = 0

        # Media clock anchor (seconds elapsed from first seen PTS)
        self._clock_base_pts: Optional[int] = None
        self._clock_last_pts: Optional[int] = None
        self._clock_elapsed_sec: float = 0.0

    @property
    def media_time_sec(self) -> float:
        return self._clock_elapsed_sec

    def audio_summary(self) -> Dict[int, str]:
        return {
            pid: f"{st.codec}@{st.sample_rate}Hz/{st.channels}ch"
            for pid, st in self.audio_tracks.items()
        }

    def _advance_clock(self, pts: int) -> None:
        if self._clock_base_pts is None:
            self._clock_base_pts = pts
            self._clock_last_pts = pts
            self._clock_elapsed_sec = 0.0
            return
        assert self._clock_last_pts is not None
        diff = (pts - self._clock_last_pts) & (PTS_MOD - 1)
        if diff >= PTS_HALF:
            # B-frame reordering or small backward jump: ignore
            return
        # Guard against huge PTS discontinuities (> 5s jump)
        if diff <= 5 * 90000:
            self._clock_elapsed_sec += diff / 90000.0
        self._clock_last_pts = pts

    def _parse_pat(self, payload: bytes) -> None:
        if not payload:
            return
        ptr = payload[0]
        off = 1 + ptr
        if off + 8 > len(payload):
            return
        sec = payload[off:]
        if sec[0] != 0x00:
            return
        sec_len = ((sec[1] & 0x0F) << 8) | sec[2]
        end = min(len(sec), 3 + sec_len - 4)
        pos = 8
        while pos + 4 <= end:
            prog_num = (sec[pos] << 8) | sec[pos + 1]
            pid = ((sec[pos + 2] & 0x1F) << 8) | sec[pos + 3]
            if prog_num != 0 and pid != 0x1FFF:
                if self.pmt_pid != pid:
                    self.pmt_pid = pid
                    self._pmt_buf.clear()
                    self._pmt_expected_len = 0
                return
            pos += 4

    def _feed_pmt(self, pusi: int, payload: bytes) -> None:
        if not payload:
            return
        if pusi:
            ptr = payload[0]
            off = 1 + ptr
            if off + 3 > len(payload):
                return
            sec = payload[off:]
            if sec[0] != 0x02:
                return
            sec_len = ((sec[1] & 0x0F) << 8) | sec[2]
            self._pmt_buf = bytearray(sec)
            self._pmt_expected_len = 3 + sec_len
        elif self._pmt_expected_len > 0:
            self._pmt_buf.extend(payload)
        else:
            return

        if len(self._pmt_buf) >= self._pmt_expected_len >= 16:
            self._parse_pmt_section(bytes(self._pmt_buf[: self._pmt_expected_len]))
            self._pmt_buf.clear()
            self._pmt_expected_len = 0

    @staticmethod
    def _classify_stream(stream_type: int, descriptors: bytes) -> Optional[str]:
        if stream_type in (0x03, 0x04):
            return "mp2"
        if stream_type == 0x0F:
            return "aac_adts"
        if stream_type == 0x11:
            return "aac_latm"
        if stream_type == 0x81:
            return "ac3"
        if stream_type == 0x87:
            return "eac3"
        if stream_type == 0x06:
            # Parse DVB descriptor loop for AC-3 (0x6A), E-AC-3 (0x7A), or registration (0x05)
            p = 0
            n = len(descriptors)
            while p + 2 <= n:
                tag = descriptors[p]
                dlen = descriptors[p + 1]
                data = descriptors[p + 2 : p + 2 + dlen]
                if tag == 0x6A:
                    return "ac3"
                if tag == 0x7A:
                    return "eac3"
                if tag == 0x05 and len(data) >= 4:
                    fmt = data[:4]
                    if fmt == b"AC-3":
                        return "ac3"
                    if fmt in (b"EAC3", b"EC-3"):
                        return "eac3"
                p += 2 + dlen
        return None

    def _parse_pmt_section(self, sec: bytes) -> None:
        if len(sec) < 16 or sec[0] != 0x02:
            return
        self.pcr_pid = ((sec[8] & 0x1F) << 8) | sec[9]
        prog_info_len = ((sec[10] & 0x0F) << 8) | sec[11]
        pos = 12 + prog_info_len
        end = len(sec) - 4  # exclude CRC32

        new_video = set()
        found_audio: Dict[int, str] = {}
        while pos + 5 <= end:
            stype = sec[pos]
            es_pid = ((sec[pos + 1] & 0x1F) << 8) | sec[pos + 2]
            es_info_len = ((sec[pos + 3] & 0x0F) << 8) | sec[pos + 4]
            descs = sec[pos + 5 : pos + 5 + es_info_len]
            pos += 5 + es_info_len

            if stype in VIDEO_STREAM_TYPES:
                new_video.add(es_pid)
            else:
                codec = self._classify_stream(stype, descs)
                if codec:
                    found_audio[es_pid] = codec

        if new_video:
            self.video_pids = new_video
        for pid, codec in found_audio.items():
            existing = self.audio_tracks.get(pid)
            if existing is None or existing.codec != codec:
                self.audio_tracks[pid] = _AudioTrackState(pid=pid, codec=codec)

    def _emit_pending_audio(
        self,
        st: _AudioTrackState,
        next_pts: Optional[int],
        out: bytearray,
    ) -> None:
        if not st.pending_packets:
            return

        if not st.pending_muted:
            if st.modified_ever:
                for p in st.pending_packets:
                    out.extend(_rewrite_ts_cc(p, self.cc_map))
            else:
                for p in st.pending_packets:
                    afc = (p[3] >> 4) & 0x03
                    if afc in (1, 3):
                        self.cc_map[st.pid] = ((p[3] & 0x0F) + 1) & 0x0F
                    out.extend(p)
            st.pending_packets.clear()
            return

        # Muted: replace this audio PES with codec-matched silent frames preserving PTS & duration
        frame = self.frame_bank.get_frame(st.codec, st.sample_rate, st.channels)
        if not frame:
            # Ultra-safe fallback: pass original packets if FFmpeg failed to synthesize frame
            for p in st.pending_packets:
                out.extend(_rewrite_ts_cc(p, self.cc_map) if st.modified_ever else p)
            st.pending_packets.clear()
            return

        st.modified_ever = True
        samples = CODEC_SAMPLES_PER_FRAME.get(st.codec, 1024)
        frame_dur_90k = (samples * 90000.0) / max(8000, st.sample_rate)

        dur_90k: Optional[int] = None
        if st.pending_pts is not None and next_pts is not None:
            delta = (next_pts - st.pending_pts) & (PTS_MOD - 1)
            if 0 < delta <= int(frame_dur_90k * 12):
                dur_90k = delta
                st.last_dur_90k = delta
        if dur_90k is None:
            dur_90k = st.last_dur_90k if st.last_dur_90k > 0 else int(round(frame_dur_90k))

        n_frames = max(1, min(12, int(round(dur_90k / frame_dur_90k))))
        # Default stream_id: 0xBD for AC-3/E-AC-3 private stream 1, 0xC0 for MPEG/AAC
        sid = st.pending_stream_id
        if sid not in range(0xC0, 0xE0) and sid != 0xBD:
            sid = 0xBD if st.codec in ("ac3", "eac3") else 0xC0

        silent_ts = _pack_audio_pes_ts(
            pid=st.pid,
            stream_id=sid,
            pts_90k=st.pending_pts,
            es_payload=frame * n_frames,
            cc_map=self.cc_map,
        )
        out.extend(silent_ts)
        st.pending_packets.clear()

    def process_packet(self, pkt: bytes, muted: bool, out: bytearray) -> None:
        """Feed one 188-byte TS packet and append filtered TS bytes to `out`."""
        pid, pusi, payload = _ts_payload(pkt)

        if pid == 0x0000 and pusi:
            self._parse_pat(payload)
            out.extend(pkt)
            return

        if self.pmt_pid is not None and pid == self.pmt_pid:
            self._feed_pmt(pusi, payload)
            out.extend(pkt)
            return

        # Advance media clock from video PTS (or audio PTS if audio-only stream)
        if pusi and (pid in self.video_pids or (not self.video_pids and pid in self.audio_tracks)):
            _, pts, _ = _parse_pes_header(payload)
            if pts is not None:
                self._advance_clock(pts)

        st = self.audio_tracks.get(pid)
        if st is None:
            out.extend(pkt)
            return

        # If this audio PID also happens to carry PCR (rare), keep non-payload adaptation packets intact
        if not payload:
            out.extend(_rewrite_ts_cc(pkt, self.cc_map) if st.modified_ever else pkt)
            return

        if pusi:
            sid, pts, es = _parse_pes_header(payload)
            if not st.probed and es:
                probed = _probe_audio_es_params(st.codec, es)
                if probed:
                    st.sample_rate, st.channels = probed
                    st.probed = True
            # Flush previous pending audio PES now that we know `next_pts = pts`
            self._emit_pending_audio(st, next_pts=pts, out=out)
            # Start collecting this PES
            st.pending_packets = [pkt]
            st.pending_stream_id = sid if sid is not None else (0xBD if st.codec in ("ac3", "eac3") else 0xC0)
            st.pending_pts = pts
            st.pending_muted = muted
            # When NOT muted and never modified yet, we could emit immediately,
            # keeping 1-PES (~21-32ms) pending ensures seamless transition on the exact PES boundary.
        else:
            if st.pending_packets:
                st.pending_packets.append(pkt)
            else:
                # Continuation packet before first PUSI at stream start
                out.extend(_rewrite_ts_cc(pkt, self.cc_map) if st.modified_ever else pkt)

    def flush(self, out: bytearray) -> None:
        for st in self.audio_tracks.values():
            self._emit_pending_audio(st, next_pts=None, out=out)


# ---------------------------------------------------------------------------
# Sidecar Non-Blocking FFmpeg Analyzer + Lookahead AnthemGuard
# ---------------------------------------------------------------------------

class AnthemGuard:
    """
    Per-session stream guard for TaoHub.

    Usage inside TaoHub `Session.feed()` or `serve_raw_ts()`:
        guard = anthem_guard.create_for_channel(channel_id, info, tags, ffmpeg_bin=FFMPEG)
        try:
            while ...:
                block = stream.read(32768)
                if not block:
                    break
                if guard:
                    block = guard.process(block)
                if block:
                    sink.write(block)
            if guard:
                tail = guard.flush()
                if tail:
                    sink.write(tail)
        finally:
            if guard:
                guard.close()
    """

    def __init__(
        self,
        detector: AnthemDetector,
        config: AnthemConfig,
        ffmpeg_bin: str = "ffmpeg",
        label: str = "hk",
        enable_visual: Optional[bool] = None,
    ):
        self.detector = detector
        self.config = config
        self.ffmpeg_bin = ffmpeg_bin
        self.label = label
        self.visual_active = (
            bool(enable_visual)
            if enable_visual is not None
            else (config.visual_enabled and (detector.has_end_visual or detector.has_intro_visual))
        )

        self._muter = TsAudioMuter(get_silent_frame_bank(ffmpeg_bin))
        self._ts_residual = bytearray()
        # Lookahead queue of (arrival_media_t, pkt_bytes)
        self._queue: Deque[Tuple[float, bytes]] = collections.deque()
        self._in_clock_base: Optional[int] = None
        self._in_clock_last: Optional[int] = None
        self._in_media_t: float = 0.0
        self._start_mono = time.monotonic()

        # Shared detection trace written by sidecar reader threads, read by emit thread
        self._trace_lock = threading.Lock()
        self._aud_trace: Deque[Tuple[float, float, float]] = collections.deque(maxlen=400)
        self._vis_trace: Deque[Tuple[float, bool, bool]] = collections.deque(maxlen=400)

        # Mute state machine
        self._muted: bool = False
        self._mute_reason: str = ""
        self._mute_start_t: float = 0.0
        self._seen_end_card: bool = False
        self._max_pos_sec: float = 0.0
        self._last_aud_hit_t: float = -999.0
        self._cooldown_until_t: float = -999.0

        # Non-blocking sidecar FFmpeg worker(s)
        self._closed = threading.Event()
        self._aud_q: "queue.Queue[Optional[bytes]]" = queue.Queue(maxsize=96)
        self._vis_q: Optional["queue.Queue[Optional[bytes]]"] = (
            queue.Queue(maxsize=96) if self.visual_active else None
        )
        self._procs: List[subprocess.Popen] = []
        self._threads: List[threading.Thread] = []

        self._start_audio_sidecar()
        if self.visual_active:
            self._start_visual_sidecar()

    def status(self) -> Dict[str, Any]:
        return {
            "active": not self._closed.is_set(),
            "muted": self._muted,
            "reason": self._mute_reason,
            "lookahead_sec": self.config.lookahead_sec,
            "visual_enabled": self.visual_active,
            "audio_pids": self._muter.audio_summary(),
        }

    # --- Sidecar FFmpeg workers (strictly non-blocking to live playback) ---

    def _start_audio_sidecar(self) -> None:
        cmd = [
            self.ffmpeg_bin,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-fflags",
            "+discardcorrupt",
            "-analyzeduration",
            "1500000",
            "-probesize",
            "2000000",
            "-f",
            "mpegts",
            "-i",
            "pipe:0",
            "-vn",
            "-sn",
            "-dn",
            "-map",
            "0:a:0?",
            "-af",
            "aresample=8000:async=1000",
            "-ac",
            "1",
            "-ar",
            str(AnthemDetector.SR),
            "-f",
            "s16le",
            "pipe:1",
        ]
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            log.warning("[%s] Failed to start anthem audio analyzer: %s", self.label, exc)
            return

        self._procs.append(proc)
        t_feed = threading.Thread(
            target=self._pipe_feeder, args=(self._aud_q, proc), name=f"anthem-af-{self.label}", daemon=True
        )
        t_read = threading.Thread(
            target=self._audio_reader, args=(proc,), name=f"anthem-ar-{self.label}", daemon=True
        )
        self._threads.extend((t_feed, t_read))
        t_feed.start()
        t_read.start()

    def _start_visual_sidecar(self) -> None:
        assert self._vis_q is not None
        cmd = [
            self.ffmpeg_bin,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-fflags",
            "+discardcorrupt",
            "-analyzeduration",
            "1500000",
            "-probesize",
            "2000000",
            "-f",
            "mpegts",
            "-i",
            "pipe:0",
            "-an",
            "-sn",
            "-dn",
            "-map",
            "0:v:0?",
            "-vf",
            f"fps=4,scale={VISUAL_THUMB_W}:{VISUAL_THUMB_H}",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            log.warning("[%s] Failed to start anthem visual analyzer: %s", self.label, exc)
            self.visual_active = False
            return

        self._procs.append(proc)
        t_feed = threading.Thread(
            target=self._pipe_feeder, args=(self._vis_q, proc), name=f"anthem-vf-{self.label}", daemon=True
        )
        t_read = threading.Thread(
            target=self._visual_reader, args=(proc,), name=f"anthem-vr-{self.label}", daemon=True
        )
        self._threads.extend((t_feed, t_read))
        t_feed.start()
        t_read.start()

    def _pipe_feeder(self, q: "queue.Queue[Optional[bytes]]", proc: subprocess.Popen) -> None:
        stdin = proc.stdin
        if stdin is None:
            return
        try:
            while not self._closed.is_set():
                try:
                    chunk = q.get(timeout=0.3)
                except queue.Empty:
                    continue
                if chunk is None:
                    break
                stdin.write(chunk)
        except (BrokenPipeError, OSError, ValueError):
            pass
        finally:
            try:
                stdin.close()
            except OSError:
                pass

    def _audio_reader(self, proc: subprocess.Popen) -> None:
        stdout = proc.stdout
        if stdout is None or np is None:
            return
        hop_bytes = AnthemDetector.HOP * 2  # s16le mono
        overlap = AnthemDetector.NFFT - AnthemDetector.HOP  # 448 samples
        prev_tail = np.zeros(overlap, dtype=np.float32)
        spec_ring: Deque[Any] = collections.deque(maxlen=self.detector.patch_len)
        hop_idx = 0
        buf = bytearray()
        try:
            while not self._closed.is_set():
                chunk = stdout.read(hop_bytes * 2)
                if not chunk:
                    break
                buf.extend(chunk)
                while len(buf) >= hop_bytes:
                    raw = bytes(buf[:hop_bytes])
                    del buf[:hop_bytes]
                    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
                    pcm_2048 = np.concatenate((prev_tail, pcm))
                    prev_tail = pcm[-overlap:]
                    spec_ring.append(self.detector.extract_band_frame(pcm_2048))
                    hop_idx += 1
                    aud_t_end = hop_idx * 0.20
                    if len(spec_ring) >= self.detector.patch_len:
                        sc, pos = self.detector.score_spec_window(spec_ring)
                        with self._trace_lock:
                            self._aud_trace.append((aud_t_end, sc, pos))
                        if self.config.debug and sc >= (self.config.audio_threshold - 0.10):
                            log.debug(
                                "[%s] anthem audio score=%.3f pos=%.1fs @ t=%.2fs",
                                self.label, sc, pos, aud_t_end,
                            )
        except (OSError, ValueError):
            pass

    def _visual_reader(self, proc: subprocess.Popen) -> None:
        stdout = proc.stdout
        if stdout is None or np is None:
            return
        frame_idx = 0
        buf = bytearray()
        try:
            while not self._closed.is_set():
                chunk = stdout.read(VISUAL_THUMB_BYTES)
                if not chunk:
                    break
                buf.extend(chunk)
                while len(buf) >= VISUAL_THUMB_BYTES:
                    raw = bytes(buf[:VISUAL_THUMB_BYTES])
                    del buf[:VISUAL_THUMB_BYTES]
                    vt = frame_idx * 0.25
                    frame_idx += 1
                    is_in, is_end, incc, encc = self.detector.score_frame(
                        raw, check_intro=self.config.visual_intro_enabled
                    )
                    with self._trace_lock:
                        self._vis_trace.append((vt, is_in, is_end))
                    if self.config.debug and (is_in or is_end):
                        log.debug(
                            "[%s] anthem visual intro=%s(%.2f) end=%s(%.2f) @ t=%.2fs",
                            self.label, is_in, incc, is_end, encc, vt,
                        )
        except (OSError, ValueError):
            pass

    def _enqueue_sidecar(self, data: bytes) -> None:
        if not data or self._closed.is_set():
            return
        try:
            self._aud_q.put_nowait(data)
        except queue.Full:
            pass
        if self._vis_q is not None:
            try:
                self._vis_q.put_nowait(data)
            except queue.Full:
                pass

    # --- Media timestamp & mute state machine ---

    def _track_incoming_time(self, pkt: bytes) -> float:
        pid, pusi, payload = _ts_payload(pkt)
        if pusi and payload:
            _, pts, _ = _parse_pes_header(payload)
            if pts is not None:
                if self._in_clock_base is None:
                    self._in_clock_base = pts
                    self._in_clock_last = pts
                    self._in_media_t = 0.0
                else:
                    assert self._in_clock_last is not None
                    diff = (pts - self._in_clock_last) & (PTS_MOD - 1)
                    if diff < PTS_HALF and diff <= 5 * 90000:
                        self._in_media_t += diff / 90000.0
                        self._in_clock_last = pts
        return self._in_media_t

    def _evaluate_mute(self, play_t: float) -> bool:
        """
        Evaluate mute state at delayed playout time `play_t`.

        With lookahead_sec=2.8s, sidecar audio analysis has already scored windows
        ending up to `play_t + 2.8s`, which cover `[play_t - 0.2s .. play_t + 2.8s]`,
        achieving zero-leak muting on the very first beat of the anthem.
        """
        cfg = self.config
        aud_hits = 0
        aud_max_sc = 0.0
        aud_max_pos = 0.0
        vis_intro_now = False
        vis_end_now = False
        vis_has_sample = False

        # A 3.0s audio window ending at `at` covers audio in [at - 3.0s, at].
        # So any window with `play_t - 0.25 <= at <= play_t + 3.15` overlaps `play_t`!
        win_lo = play_t - 0.25
        win_hi = play_t + 3.15

        with self._trace_lock:
            for at, sc, pos in self._aud_trace:
                if win_lo <= at <= win_hi:
                    if sc > aud_max_sc:
                        aud_max_sc = sc
                    if sc >= cfg.audio_threshold:
                        aud_hits += 1
                        if pos > aud_max_pos:
                            aud_max_pos = pos
            # Low-lookahead fallback (when lookahead_sec < 1.5s, also check latest 5 hops)
            if aud_hits == 0 and cfg.lookahead_sec < 1.5 and len(self._aud_trace) >= 2:
                for at, sc, pos in list(self._aud_trace)[-5:]:
                    if sc >= cfg.audio_threshold:
                        aud_hits += 1
                        aud_max_sc = max(aud_max_sc, sc)
                        aud_max_pos = max(aud_max_pos, pos)

            if self.visual_active:
                latest_end_vt = -1.0
                for vt, is_in, is_end in self._vis_trace:
                    if (play_t - 0.35) <= vt <= (play_t + 0.30) and is_in:
                        vis_intro_now = True
                    if (play_t - 0.75) <= vt <= (play_t + 0.45):
                        vis_has_sample = True
                        if vt >= latest_end_vt:
                            latest_end_vt = vt
                            vis_end_now = bool(is_end)

        if aud_hits >= cfg.audio_min_hits:
            self._last_aud_hit_t = play_t
            if aud_max_pos > self._max_pos_sec:
                self._max_pos_sec = aud_max_pos

        if not self._muted:
            if play_t < self._cooldown_until_t:
                return False
            trig = ""
            if vis_intro_now and cfg.visual_intro_enabled:
                trig = "visual_intro"
            elif vis_end_now:
                trig = "visual_end_card"
            elif aud_hits >= cfg.audio_min_hits:
                trig = f"audio_fp(sc={aud_max_sc:.2f},pos={aud_max_pos:.1f}s)"
            if trig:
                self._muted = True
                self._mute_reason = trig
                self._mute_start_t = play_t
                self._seen_end_card = vis_end_now
                self._max_pos_sec = aud_max_pos
                self._last_aud_hit_t = play_t
                log.info("[%s] >>> ANTHEM MUTE ON [%s] @ t=%.2fs", self.label, trig, play_t)
            return self._muted

        # Currently muted: hold through end card, unmute immediately on next frame after end card
        if vis_end_now:
            if not self._seen_end_card:
                log.info("[%s] Anthem end card detected @ t=%.2fs -> holding until next frame", self.label, play_t)
            self._seen_end_card = True
            return True

        elapsed = max(0.0, play_t - self._mute_start_t)
        unmute_reason = ""
        if self._seen_end_card and vis_has_sample and not vis_end_now:
            unmute_reason = "visual_end_card_next_frame"
        elif elapsed >= cfg.max_mute_sec:
            unmute_reason = f"max_duration({elapsed:.1f}s)"
        elif (
            not self._seen_end_card
            and self._max_pos_sec >= cfg.finale_pos_sec
            and (play_t - self._last_aud_hit_t) >= cfg.audio_end_silence_sec
        ):
            unmute_reason = f"audio_ended(pos={self._max_pos_sec:.1f}s)"
        elif (
            not self._seen_end_card
            and elapsed >= 10.0
            and (play_t - self._last_aud_hit_t) >= cfg.audio_lost_sec
        ):
            unmute_reason = f"audio_lost({elapsed:.1f}s)"

        if unmute_reason:
            self._muted = False
            self._mute_reason = ""
            self._seen_end_card = False
            self._max_pos_sec = 0.0
            self._cooldown_until_t = play_t + cfg.cooldown_sec
            log.info(
                "[%s] <<< ANTHEM MUTE OFF [%s] (muted_for=%.2fs @ t=%.2fs)",
                self.label, unmute_reason, elapsed, play_t,
            )
        return self._muted

    # --- Public stream API ---

    def process(self, chunk: bytes) -> bytes:
        """
        Accept raw TS bytes from Tvheadend and return filtered TS bytes ready
        for TaoHub's FFmpeg encoder or raw TS client.
        """
        if not chunk:
            return b""
        self._enqueue_sidecar(chunk)

        self._ts_residual.extend(chunk)
        buf = self._ts_residual
        n = len(buf)
        pos = 0

        # Align to 188-byte MPEG-TS packet sync boundaries
        while pos + TS_PACKET_SIZE <= n:
            if buf[pos] != TS_SYNC_BYTE:
                nxt = buf.find(TS_SYNC_BYTE, pos + 1)
                if nxt < 0:
                    pos = n
                    break
                pos = nxt
                continue
            # Double-check next sync byte when available
            if pos + TS_PACKET_SIZE < n and buf[pos + TS_PACKET_SIZE] != TS_SYNC_BYTE:
                pos += 1
                continue
            pkt = bytes(buf[pos : pos + TS_PACKET_SIZE])
            pos += TS_PACKET_SIZE
            pkt_t = self._track_incoming_time(pkt)
            self._queue.append((pkt_t, pkt))

        if pos > 0:
            del buf[:pos]

        # Emit packets whose timestamp is at least `lookahead_sec` behind current incoming head
        out = bytearray()
        lookahead = self.config.lookahead_sec
        latest_t = self._in_media_t
        # Wall-clock fallback if stream lacks PTS for initial packets
        wall_elapsed = time.monotonic() - self._start_mono
        can_emit_all = (lookahead <= 0.0)

        while self._queue:
            pkt_t, pkt = self._queue[0]
            if not can_emit_all:
                lag = latest_t - pkt_t
                if lag < lookahead and wall_elapsed < (lookahead + 1.5):
                    break
                if lag < lookahead and self._in_clock_base is not None:
                    break
            self._queue.popleft()
            muted = self._evaluate_mute(pkt_t)
            self._muter.process_packet(pkt, muted=muted, out=out)

        return bytes(out)

    def flush(self) -> bytes:
        """Flush any buffered lookahead packets and pending audio PES on stream EOF."""
        out = bytearray()
        while self._queue:
            pkt_t, pkt = self._queue.popleft()
            muted = self._evaluate_mute(pkt_t)
            self._muter.process_packet(pkt, muted=muted, out=out)
        self._muter.flush(out)
        return bytes(out)

    def close(self) -> None:
        """Cleanly shut down sidecar FFmpeg processes and feeder threads."""
        if self._closed.is_set():
            return
        self._closed.set()
        for q in (self._aud_q, self._vis_q):
            if q is not None:
                try:
                    q.put_nowait(None)
                except queue.Full:
                    pass
        for proc in self._procs:
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None:
                    try:
                        pipe.close()
                    except OSError:
                        pass
            try:
                if proc.poll() is None:
                    proc.terminate()
            except OSError:
                pass
        deadline = time.monotonic() + 1.5
        for proc in self._procs:
            rem = max(0.05, deadline - time.monotonic())
            try:
                proc.wait(timeout=rem)
            except Exception:
                try:
                    proc.kill()
                    proc.wait(timeout=0.5)
                except Exception:
                    pass
        self._procs.clear()


# ---------------------------------------------------------------------------
# TaoHub Convenience Factory
# ---------------------------------------------------------------------------

def create_for_channel(
    channel_id: str,
    channel_info: Optional[Dict[str, Any]],
    tag_items: Optional[Sequence[Dict[str, Any]]] = None,
    ffmpeg_bin: Optional[str] = None,
    mode: str = "hls",
    config: Optional[AnthemConfig] = None,
) -> Optional[AnthemGuard]:
    """
    Create an AnthemGuard for a TaoHub playback session if the channel matches
    the HK TV station rules. Returns None for non-HK channels or if disabled.

    Parameters
    ----------
    channel_id : str
        Tvheadend channel UUID.
    channel_info : dict or None
        Entry from TaoHub's `channels()` matching `channel_id`.
    tag_items : list of dict or None
        Result from TaoHub's `channel_tags()`.
    ffmpeg_bin : str or None
        Path to FFmpeg binary (defaults to TaoHub's `/usr/local/bin/ffmpeg` or PATH).
    mode : str
        TaoHub playback path: `'hls'` (transcode/copy), `'audio'`, or `'raw_ts'`.
    config : AnthemConfig or None
        Optional explicit config; defaults to `AnthemConfig.from_env()`.
    """
    cfg = config or AnthemConfig.from_env()
    if not cfg.enabled:
        return None
    if mode == "raw_ts" and not cfg.raw_ts_enabled:
        return None
    if mode == "audio" and not cfg.audio_mode_enabled:
        return None
    if not should_guard_channel(channel_info, tag_items=tag_items, config=cfg):
        return None

    detector = get_shared_detector(cfg.fp_path)
    if detector is None:
        return None

    ff = ffmpeg_bin or shutil.which("ffmpeg") or "/usr/local/bin/ffmpeg"
    ch_name = (channel_info or {}).get("name") or channel_id[:8]
    enable_visual = False if mode == "audio" else None
    log.info(
        "AnthemGuard attached: channel=%s mode=%s lookahead=%.1fs visual=%s",
        ch_name,
        mode,
        cfg.lookahead_sec,
        bool(enable_visual if enable_visual is not None else (cfg.visual_enabled and (detector.has_end_visual or detector.has_intro_visual))),
    )
    return AnthemGuard(
        detector=detector,
        config=cfg,
        ffmpeg_bin=ff,
        label=f"{ch_name}:{mode}",
        enable_visual=enable_visual,
    )
