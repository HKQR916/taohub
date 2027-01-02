#!/usr/bin/env python3
"""
CLI utility to build, inspect, extend (multi-edition), and offline-test
`anthem_fp.npz` fingerprint banks for TaoHub AnthemGuard.

Examples:
  # 1. Inspect an existing anthem_fp.npz (e.g. copied from mytv-gd-switcher)
  python3 build_anthem_fp.py info anthem_fp.npz

  # 2. Build a new fingerprint bank from a recorded anthem clip (e.g. TVB 18:29)
  python3 build_anthem_fp.py build \
      --audio tvb_jade_1829.ts --start 85.0 --end 132.0 --name tvb_isd \
      --end-card-ts tvb_jade_1829.ts --end-card-time 130.5 \
      -o anthem_fp.npz

  # 3. Append another HK station's arrangement (e.g. RTHK / ViuTV / HOY)
  python3 build_anthem_fp.py add-edition \
      --fp anthem_fp.npz --audio rthk31_anthem.ts --start 10.0 --end 57.0 --name rthk31 \
      -o anthem_fp.npz

  # 4. Offline end-to-end verification on any recorded .ts file
  python3 build_anthem_fp.py test \
      --fp anthem_fp.npz --input hoy77_1829.ts --output hoy77_muted.ts
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from typing import List, Optional, Tuple

import numpy as np

from anthem_guard import (
    AnthemConfig,
    AnthemDetector,
    AnthemGuard,
    VISUAL_THUMB_BYTES,
    VISUAL_THUMB_H,
    VISUAL_THUMB_W,
)


def _ffmpeg_bin(explicit: Optional[str] = None) -> str:
    return explicit or shutil.which("ffmpeg") or "/usr/local/bin/ffmpeg"


def _extract_audio_patches(
    media_path: str,
    start_sec: float,
    end_sec: Optional[float],
    patch_len: int,
    ffmpeg: str,
) -> Tuple[np.ndarray, np.ndarray]:
    """Decode audio to 8kHz mono PCM and extract unit-normalized 24-band log-spec patches."""
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if start_sec > 0:
        cmd += ["-ss", f"{start_sec:.3f}"]
    cmd += ["-i", media_path]
    if end_sec is not None and end_sec > start_sec:
        cmd += ["-t", f"{end_sec - start_sec:.3f}"]
    cmd += [
        "-vn", "-sn", "-dn",
        "-ac", "1", "-ar", str(AnthemDetector.SR),
        "-f", "s16le", "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if len(pcm) < AnthemDetector.NFFT + AnthemDetector.HOP * patch_len:
        raise ValueError(f"Audio clip too short ({len(pcm)/AnthemDetector.SR:.2f}s) for patch_len={patch_len}")

    win = np.hanning(AnthemDetector.NFFT).astype(np.float32)
    freqs = np.fft.rfftfreq(AnthemDetector.NFFT, 1.0 / AnthemDetector.SR)
    edges = np.geomspace(200.0, 3600.0, 25)
    band_masks = []
    for b_i in range(24):
        m = (freqs >= edges[b_i]) & (freqs < edges[b_i + 1])
        if not m.any():
            m[int(np.argmin(np.abs(freqs - 0.5 * (edges[b_i] + edges[b_i + 1]))))] = True
        band_masks.append(m)

    frames: List[np.ndarray] = []
    pos = 0
    while pos + AnthemDetector.NFFT <= len(pcm):
        seg = pcm[pos : pos + AnthemDetector.NFFT] * win
        mag = np.abs(np.fft.rfft(seg)) ** 2
        row = np.empty(24, dtype=np.float32)
        for b_i, m in enumerate(band_masks):
            row[b_i] = np.log1p(float(mag[m].mean()))
        frames.append(row)
        pos += AnthemDetector.HOP

    spec = np.stack(frames, axis=0)  # [T, 24]
    patches: List[np.ndarray] = []
    pos_secs: List[float] = []
    for i in range(0, len(spec) - patch_len + 1):
        v = spec[i : i + patch_len].ravel().astype(np.float32)
        v = v - v.mean()
        vn = float(np.linalg.norm(v))
        if vn <= 1e-3:
            continue
        patches.append(v / vn)
        pos_secs.append(i * 0.20)

    if not patches:
        raise ValueError("No non-silent audio patches extracted from clip.")
    return np.stack(patches, axis=0), np.asarray(pos_secs, dtype=np.float32)


def _extract_thumb(media_path: str, ts_sec: float, ffmpeg: str) -> np.ndarray:
    cmd = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-ss", f"{ts_sec:.3f}", "-i", media_path,
        "-frames:v", "1",
        "-vf", f"scale={VISUAL_THUMB_W}:{VISUAL_THUMB_H}",
        "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    if len(raw) < VISUAL_THUMB_BYTES:
        raise ValueError(f"Failed to extract thumbnail at {ts_sec}s from {media_path}")
    return np.frombuffer(raw[:VISUAL_THUMB_BYTES], dtype=np.uint8).reshape(VISUAL_THUMB_H, VISUAL_THUMB_W, 3).astype(np.float32)


def _build_end_card_features(thumb: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    # Mask bottom text strip (rows 13..17) so both Chinese & English ISD end cards match identically
    mask = np.ones((VISUAL_THUMB_H, VISUAL_THUMB_W), dtype=bool)
    mask[13:, :] = False
    fm = thumb[mask]
    efv = fm.ravel()
    efv = efv - efv.mean()
    end_rgb = efv / (float(np.linalg.norm(efv)) + 1e-6)

    mr, mg, mb = fm[:, 0], fm[:, 1], fm[:, 2]
    fc = np.concatenate([
        (mb - mr) - (mb - mr).mean(),
        (mg - 0.5 * (mr + mb)) - (mg - 0.5 * (mr + mb)).mean(),
        (mr - mg) - (mr - mg).mean(),
    ])
    end_chroma = fc / (float(np.linalg.norm(fc)) + 1e-6)
    return end_rgb.astype(np.float32), end_chroma.astype(np.float32), mask


def _build_intro_features(thumb: np.ndarray) -> np.ndarray:
    fv = thumb.ravel()
    fv = fv - fv.mean()
    return (fv / (float(np.linalg.norm(fv)) + 1e-6)).astype(np.float32)


def cmd_info(args: argparse.Namespace) -> int:
    d = np.load(args.fp, allow_pickle=False)
    print(f"File: {args.fp} ({os.path.getsize(args.fp):,} bytes)")
    for k in d.files:
        arr = d[k]
        print(f"  {k:18s} shape={str(arr.shape):16s} dtype={arr.dtype}")
    if "edition_names" in d:
        print("  Editions:", d["edition_names"].tolist())
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    ff = _ffmpeg_bin(args.ffmpeg)
    bank, pos_sec = _extract_audio_patches(args.audio, args.start, args.end, args.patch_len, ff)
    payload = {
        "audio_bank": bank,
        "audio_pos_sec": pos_sec,
        "audio_edition_idx": np.zeros(bank.shape[0], dtype=np.int32),
        "edition_names": np.asarray([args.name]),
        "patch_len": np.asarray(args.patch_len, dtype=np.int32),
    }
    if args.end_card_ts and args.end_card_time is not None:
        thumb = _extract_thumb(args.end_card_ts, args.end_card_time, ff)
        end_rgb, end_chroma, end_mask = _build_end_card_features(thumb)
        payload["end_rgb"] = end_rgb
        payload["end_chroma"] = end_chroma
        payload["end_mask"] = end_mask
    if args.intro_ts and args.intro_time is not None:
        thumb = _extract_thumb(args.intro_ts, args.intro_time, ff)
        payload["intro_rgb"] = _build_intro_features(thumb)

    np.savez_compressed(args.output, **payload)
    print(f"Saved {args.output}: patches={bank.shape[0]}, patch_len={args.patch_len}, edition={args.name}")
    return 0


def cmd_add_edition(args: argparse.Namespace) -> int:
    ff = _ffmpeg_bin(args.ffmpeg)
    d = dict(np.load(args.fp, allow_pickle=False))
    patch_len = int(d["patch_len"])
    old_bank = np.asarray(d["audio_bank"], dtype=np.float32)
    old_pos = (
        np.asarray(d["audio_pos_sec"], dtype=np.float32)
        if "audio_pos_sec" in d
        else np.arange(old_bank.shape[0], dtype=np.float32) * 0.20
    )
    old_ed_idx = (
        np.asarray(d["audio_edition_idx"], dtype=np.int32)
        if "audio_edition_idx" in d
        else np.zeros(old_bank.shape[0], dtype=np.int32)
    )
    editions = [str(x) for x in d["edition_names"].tolist()] if "edition_names" in d else ["default"]

    new_bank, new_pos = _extract_audio_patches(args.audio, args.start, args.end, patch_len, ff)
    new_idx = len(editions)
    editions.append(args.name)

    d["audio_bank"] = np.concatenate([old_bank, new_bank], axis=0)
    d["audio_pos_sec"] = np.concatenate([old_pos, new_pos], axis=0)
    d["audio_edition_idx"] = np.concatenate([old_ed_idx, np.full(new_bank.shape[0], new_idx, dtype=np.int32)], axis=0)
    d["edition_names"] = np.asarray(editions)

    np.savez_compressed(args.output, **d)
    print(
        f"Updated {args.output}: +{new_bank.shape[0]} patches (total={d['audio_bank'].shape[0]}), "
        f"editions={editions}"
    )
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    import logging
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ff = _ffmpeg_bin(args.ffmpeg)
    det = AnthemDetector(args.fp)
    cfg = AnthemConfig(
        enabled=True,
        fp_path=args.fp,
        lookahead_sec=args.lookahead,
        visual_enabled=args.visual,
        audio_threshold=args.threshold,
        debug=args.debug,
    )
    guard = AnthemGuard(detector=det, config=cfg, ffmpeg_bin=ff, label="offline-test")

    out_f = open(args.output, "wb") if args.output else None
    t0 = time.monotonic()
    total_in = 0
    total_out = 0
    try:
        with open(args.input, "rb") as f:
            while True:
                chunk = f.read(32768)
                if not chunk:
                    break
                total_in += len(chunk)
                # Pace slightly in offline mode so sidecar FFmpeg processes in sync with lookahead
                if args.pace_ms > 0:
                    time.sleep(args.pace_ms / 1000.0)
                filtered = guard.process(chunk)
                if filtered:
                    total_out += len(filtered)
                    if out_f:
                        out_f.write(filtered)
        # Allow sidecar audio pipe to drain final hops before flushing tail
        time.sleep(0.4)
        tail = guard.flush()
        if tail:
            total_out += len(tail)
            if out_f:
                out_f.write(tail)
        print(
            f"Done in {time.monotonic() - t0:.2f}s | in={total_in:,}B out={total_out:,}B | "
            f"audio_pids={guard.status()['audio_pids']}"
        )
    finally:
        guard.close()
        if out_f:
            out_f.close()
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="TaoHub AnthemGuard fingerprint builder & offline tester")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_info = sub.add_parser("info", help="Inspect an anthem_fp.npz file")
    p_info.add_argument("fp", help="Path to anthem_fp.npz")
    p_info.set_defaults(func=cmd_info)

    p_build = sub.add_parser("build", help="Build a new anthem_fp.npz from a recorded anthem clip")
    p_build.add_argument("--audio", required=True, help="Recorded .ts/.mp4/.wav containing the anthem")
    p_build.add_argument("--start", type=float, default=0.0, help="Anthem start time in seconds")
    p_build.add_argument("--end", type=float, default=None, help="Anthem end time in seconds")
    p_build.add_argument("--name", default="hk_standard", help="Edition label")
    p_build.add_argument("--patch-len", type=int, default=15, help="Audio patch length in 0.2s hops (default 15 = 3.0s)")
    p_build.add_argument("--end-card-ts", default=None, help="Optional video file to extract 《心連心》 end card")
    p_build.add_argument("--end-card-time", type=float, default=None, help="Timestamp of end card in seconds")
    p_build.add_argument("--intro-ts", default=None, help="Optional video file to extract TVB intro gate")
    p_build.add_argument("--intro-time", type=float, default=None, help="Timestamp of intro gate in seconds")
    p_build.add_argument("--ffmpeg", default=None, help="Path to ffmpeg binary")
    p_build.add_argument("-o", "--output", required=True, help="Output .npz path")
    p_build.set_defaults(func=cmd_build)

    p_add = sub.add_parser("add-edition", help="Append another station's anthem audio edition into an existing .npz")
    p_add.add_argument("--fp", required=True, help="Existing anthem_fp.npz")
    p_add.add_argument("--audio", required=True, help="Recorded clip of the new anthem edition")
    p_add.add_argument("--start", type=float, default=0.0, help="Anthem start time in seconds")
    p_add.add_argument("--end", type=float, default=None, help="Anthem end time in seconds")
    p_add.add_argument("--name", required=True, help="Edition label (e.g. rthk31, viutv, hoy77)")
    p_add.add_argument("--ffmpeg", default=None, help="Path to ffmpeg binary")
    p_add.add_argument("-o", "--output", required=True, help="Output .npz path")
    p_add.set_defaults(func=cmd_add_edition)

    p_test = sub.add_parser("test", help="Run AnthemGuard offline on a recorded .ts file")
    p_test.add_argument("--fp", required=True, help="Path to anthem_fp.npz")
    p_test.add_argument("--input", required=True, help="Input .ts recording")
    p_test.add_argument("--output", default=None, help="Optional output muted .ts file")
    p_test.add_argument("--lookahead", type=float, default=2.8, help="Lookahead buffer seconds")
    p_test.add_argument("--visual", action="store_true", help="Enable visual end-card detector")
    p_test.add_argument("--threshold", type=float, default=0.78, help="Audio similarity threshold")
    p_test.add_argument("--pace-ms", type=float, default=8.0, help="Per-chunk sleep ms for offline sidecar pacing")
    p_test.add_argument("--ffmpeg", default=None, help="Path to ffmpeg binary")
    p_test.add_argument("--debug", action="store_true", help="Verbose score logs")
    p_test.set_defaults(func=cmd_test)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
