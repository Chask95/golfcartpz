#!/usr/bin/env python3
"""
Procedural 48V electric golf cart sound generator for GolfCartB42 (Project Zomboid Build 42).

Generates 7 mono 44.1 kHz Ogg Vorbis files in 42/media/sound/:
  - GolfCartEngine.ogg               (2.00s seamless loop: whisper-quiet standby electrical hum)
  - GolfCartMotorLow.ogg             (2.00s seamless loop: warm low-speed traction motor hum)
  - GolfCartMotorHigh.ogg            (2.00s seamless loop: cruising electric hum)
  - GolfCartEngineStart.ogg          (0.45s one-shot: solenoid contactor clack + soft power-on sweep)
  - GolfCartEngineTurnOff.ogg        (0.38s one-shot: contactor click-off + capacitor discharge sweep)
  - GolfCartIgnitionFail.ogg         (0.42s one-shot: two dry solenoid relay clicks + low buzz)
  - GolfCartIgnitionFailNoPower.ogg  (0.18s one-shot: soft mechanical key-switch click)

Uses Python 3 stdlib + ffmpeg (libvorbis). All outputs are strictly mono for FMOD 3D positioning.
"""

import argparse
import math
import os
import random
import struct
import subprocess
import tempfile
import wave

SAMPLE_RATE = 44100


def write_wav_mono(path, samples):
    """Write float samples in [-1.0, 1.0] as 16-bit mono PCM WAV."""
    clamped = [max(-1.0, min(1.0, s)) for s in samples]
    pcm = struct.pack("<" + "h" * len(clamped), *(int(round(s * 32767.0)) for s in clamped))
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)


def encode_ogg(wav_path, ogg_path):
    """Encode mono WAV to mono Ogg Vorbis using ffmpeg."""
    os.makedirs(os.path.dirname(ogg_path), exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        wav_path,
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-c:a",
        "libvorbis",
        "-q:a",
        "5",
        ogg_path,
    ]
    subprocess.run(cmd, check=True)


def normalize_peak(samples, target_peak):
    peak = max((abs(s) for s in samples), default=0.0)
    if peak < 1e-9:
        return samples
    scale = target_peak / peak
    return [s * scale for s in samples]


def smooth_edge(samples, fade_in_ms=2.0, fade_out_ms=6.0):
    n = len(samples)
    fi = min(n // 2, int(SAMPLE_RATE * fade_in_ms / 1000.0))
    fo = min(n // 2, int(SAMPLE_RATE * fade_out_ms / 1000.0))
    out = list(samples)
    for i in range(fi):
        out[i] *= 0.5 * (1.0 - math.cos(math.pi * i / max(1, fi)))
    for i in range(fo):
        idx = n - 1 - i
        out[idx] *= 0.5 * (1.0 - math.cos(math.pi * i / max(1, fo)))
    return out


def make_loop_noise(n, rng, alpha=0.88):
    """Generate a seamless circularly crossfaded low-pass noise buffer of length n."""
    xfade = min(n // 4, int(SAMPLE_RATE * 0.12))
    raw_len = n + xfade
    raw = []
    lp1 = 0.0
    lp2 = 0.0
    for _ in range(raw_len):
        w = rng.uniform(-1.0, 1.0)
        lp1 = alpha * lp1 + (1.0 - alpha) * w
        lp2 = alpha * lp2 + (1.0 - alpha) * lp1
        raw.append(lp2)
    out = raw[xfade:xfade + n]
    # Equal-power crossfade the head onto the tail for click-free wraparound
    for i in range(xfade):
        t = i / xfade
        ang = t * (math.pi * 0.5)
        tail_idx = n - xfade + i
        out[tail_idx] = out[tail_idx] * math.cos(ang) + raw[i] * math.sin(ang)
    return out


def synth_engine_idle():
    """
    2.00s seamless loop: whisper-quiet 48V standby electrical hum.
    Baked peak is intentionally very low (~0.036) because Build 42's EngineSound.update()
    overrides channel volume with VehicleSounds.SOUND_VOLUME each frame.
    """
    dur = 2.0
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    samples = [0.0] * n
    # All frequencies are exact integer multiples of 0.5 Hz -> exact integer cycles over 2.0s
    for i in range(n):
        t = i / SAMPLE_RATE
        # Gentle slow amplitude breathe (0.5 Hz = 1 cycle per 2.0s)
        mod = 0.90 + 0.10 * math.sin(two_pi * 0.5 * t)
        s = (
            0.55 * math.sin(two_pi * 60.0 * t)
            + 0.25 * math.sin(two_pi * 120.0 * t + 0.4)
            + 0.12 * math.sin(two_pi * 180.0 * t + 1.1)
            + 0.05 * math.sin(two_pi * 240.0 * t + 2.0)
        )
        samples[i] = s * mod
    return normalize_peak(samples, 0.036)


def synth_motor_low():
    """
    2.00s seamless loop: warm low-speed electric golf cart traction hum.
    Crossfaded via setVolume (never setPitch) to avoid Build 42 DebugLog spam.
    """
    dur = 2.0
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    rng = random.Random(4201)

    lp_slow = make_loop_noise(n, rng, alpha=0.95)
    lp_fast = make_loop_noise(n, rng, alpha=0.78)
    hiss = normalize_peak([f - s for f, s in zip(lp_fast, lp_slow)], 0.03)

    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        mod = 0.94 + 0.04 * math.sin(two_pi * 1.0 * t) + 0.02 * math.sin(two_pi * 2.0 * t + 0.6)
        tone = (
            0.60 * math.sin(two_pi * 210.0 * t)
            + 0.24 * math.sin(two_pi * 420.0 * t + 0.35)
            + 0.08 * math.sin(two_pi * 630.0 * t + 1.05)
        )
        samples[i] = tone * mod + hiss[i]
    return normalize_peak(samples, 0.22)


def synth_motor_high():
    """
    2.00s seamless loop: gentle cruising electric hum (no harsh high-frequency whine).
    Crossfaded via setVolume (never setPitch) to avoid Build 42 DebugLog spam.
    """
    dur = 2.0
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    rng = random.Random(4211)

    lp_slow = make_loop_noise(n, rng, alpha=0.94)
    lp_fast = make_loop_noise(n, rng, alpha=0.74)
    hiss = normalize_peak([f - s for f, s in zip(lp_fast, lp_slow)], 0.04)

    samples = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        mod = 0.93 + 0.05 * math.sin(two_pi * 1.0 * t) + 0.02 * math.sin(two_pi * 2.0 * t + 0.9)
        tone = (
            0.58 * math.sin(two_pi * 340.0 * t)
            + 0.24 * math.sin(two_pi * 680.0 * t + 0.40)
            + 0.08 * math.sin(two_pi * 1020.0 * t + 1.10)
            + 0.02 * math.sin(two_pi * 1360.0 * t + 2.0)
        )
        samples[i] = tone * mod + hiss[i]
    return normalize_peak(samples, 0.22)


def add_solenoid_click(samples, start_s, dur_ms=14.0, res_hz=1350.0, amp=0.85, seed=101):
    """Mix a damped electromagnetic solenoid contactor click into samples."""
    rng = random.Random(seed)
    n = len(samples)
    start_i = int(start_s * SAMPLE_RATE)
    click_n = int(dur_ms * 0.001 * SAMPLE_RATE)
    two_pi = 2.0 * math.pi
    for j in range(click_n):
        idx = start_i + j
        if idx >= n:
            break
        t = j / SAMPLE_RATE
        env_noise = math.exp(-t / 0.0020)
        env_res = math.exp(-t / 0.0045)
        env_body = math.exp(-t / 0.0030)
        # Sharp transient + metallic relay housing resonance + low mechanical thump
        attack = min(1.0, j / max(1, int(0.0006 * SAMPLE_RATE)))
        val = (
            0.50 * rng.uniform(-1.0, 1.0) * env_noise
            + 0.38 * math.sin(two_pi * res_hz * t) * env_res
            + 0.32 * math.sin(two_pi * 260.0 * t) * env_body
        ) * attack * amp
        samples[idx] += val


def synth_engine_start():
    """0.45s one-shot: crisp solenoid contactor clack + soft rising power-on hum."""
    dur = 0.45
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    samples = [0.0] * n

    # Soft rising electric power-on hum sweep (180 Hz -> 420 Hz)
    sweep_start = 0.015
    sweep_dur = 0.30
    phase = 0.0
    phase2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        if sweep_start <= t <= sweep_start + sweep_dur:
            u = (t - sweep_start) / sweep_dur
            freq = 180.0 + (420.0 - 180.0) * (u ** 0.85)
            phase += two_pi * freq / SAMPLE_RATE
            phase2 += two_pi * (freq * 2.0) / SAMPLE_RATE
            env = math.sin(math.pi * u) ** 1.15
            samples[i] += 0.24 * env * (0.78 * math.sin(phase) + 0.22 * math.sin(phase2))

    # Crisp 12ms electromagnetic contactor clack at start
    add_solenoid_click(samples, start_s=0.008, dur_ms=12.0, res_hz=1350.0, amp=0.90, seed=4202)
    return smooth_edge(normalize_peak(samples, 0.36), fade_in_ms=1.5, fade_out_ms=18.0)


def synth_engine_turn_off():
    """0.38s one-shot: contactor click-off + brief falling capacitor/inverter discharge whine."""
    dur = 0.38
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    samples = [0.0] * n

    sweep_start = 0.012
    sweep_dur = 0.25
    phase = 0.0
    phase2 = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        if sweep_start <= t <= sweep_start + sweep_dur:
            u = (t - sweep_start) / sweep_dur
            freq = 380.0 * ((110.0 / 380.0) ** u)
            phase += two_pi * freq / SAMPLE_RATE
            phase2 += two_pi * (freq * 2.0) / SAMPLE_RATE
            env = (1.0 - u) ** 1.45 * min(1.0, u / 0.06)
            samples[i] += 0.26 * env * (0.80 * math.sin(phase) + 0.20 * math.sin(phase2))

    add_solenoid_click(samples, start_s=0.006, dur_ms=13.0, res_hz=1120.0, amp=0.80, seed=4203)
    return smooth_edge(normalize_peak(samples, 0.34), fade_in_ms=1.5, fade_out_ms=18.0)


def synth_ignition_fail():
    """0.42s one-shot: two rapid dry solenoid relay clicks + brief low electrical buzz."""
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    two_pi = 2.0 * math.pi
    samples = [0.0] * n

    # Two rapid relay clicks
    add_solenoid_click(samples, start_s=0.020, dur_ms=12.0, res_hz=1420.0, amp=0.85, seed=4204)
    add_solenoid_click(samples, start_s=0.180, dur_ms=12.0, res_hz=1280.0, amp=0.78, seed=4205)

    # Brief weak 120 Hz electrical buzz between/after clicks
    for burst_start, burst_dur, amp in ((0.032, 0.085, 0.14), (0.192, 0.095, 0.11)):
        for i in range(n):
            t = i / SAMPLE_RATE
            if burst_start <= t <= burst_start + burst_dur:
                u = (t - burst_start) / burst_dur
                env = math.sin(math.pi * u)
                samples[i] += amp * env * (
                    0.65 * math.sin(two_pi * 120.0 * t)
                    + 0.35 * math.sin(two_pi * 240.0 * t + 0.5)
                )

    return smooth_edge(normalize_peak(samples, 0.36), fade_in_ms=1.5, fade_out_ms=14.0)


def synth_ignition_fail_no_power():
    """0.18s one-shot: single soft mechanical key-switch click."""
    dur = 0.18
    n = int(SAMPLE_RATE * dur)
    samples = [0.0] * n
    add_solenoid_click(samples, start_s=0.015, dur_ms=9.0, res_hz=1750.0, amp=0.65, seed=4206)
    return smooth_edge(normalize_peak(samples, 0.28), fade_in_ms=1.5, fade_out_ms=12.0)


def main():
    parser = argparse.ArgumentParser(description="Generate electric golf cart Ogg Vorbis audio assets.")
    parser.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = parser.parse_args()

    out_dir = os.path.join(args.repo, "42", "media", "sound")
    os.makedirs(out_dir, exist_ok=True)

    sounds = [
        ("GolfCartEngine.ogg", synth_engine_idle),
        ("GolfCartMotorLow.ogg", synth_motor_low),
        ("GolfCartMotorHigh.ogg", synth_motor_high),
        ("GolfCartEngineStart.ogg", synth_engine_start),
        ("GolfCartEngineTurnOff.ogg", synth_engine_turn_off),
        ("GolfCartIgnitionFail.ogg", synth_ignition_fail),
        ("GolfCartIgnitionFailNoPower.ogg", synth_ignition_fail_no_power),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        for filename, builder in sounds:
            samples = builder()
            wav_path = os.path.join(tmpdir, filename.replace(".ogg", ".wav"))
            ogg_path = os.path.join(out_dir, filename)
            write_wav_mono(wav_path, samples)
            encode_ogg(wav_path, ogg_path)
            size = os.path.getsize(ogg_path)
            peak = max(abs(s) for s in samples)
            dur = len(samples) / SAMPLE_RATE
            print(f"Wrote {ogg_path} ({dur:.2f}s, peak={peak:.3f}, {size} bytes)")


if __name__ == "__main__":
    main()
