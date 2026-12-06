"""Render audition clips from RPM-indexed recordings."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import wave

import numpy as np


SAMPLE_RATE = 48_000


@dataclass(frozen=True)
class Loop:
    rpm: int
    rate: int
    samples: np.ndarray


def load_pack(folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    banks = {"on": [], "off": []}
    for entry in manifest["loops"]:
        filename = entry["file"]
        if Path(filename).name != filename or entry["layer"] not in banks or entry["rpm"] <= 0:
            raise ValueError(f"Invalid loop entry: {entry}")
        with wave.open(str(folder / filename), "rb") as wav:
            channels, rate, frames = wav.getnchannels(), wav.getframerate(), wav.getnframes()
            if wav.getsampwidth() != 2 or channels not in (1, 2) or frames < 2:
                raise ValueError(f"Expected a mono or stereo 16-bit PCM loop: {filename}")
            samples = np.frombuffer(wav.readframes(frames), dtype="<i2").reshape(-1, channels)
        samples = samples.astype(np.float32) * (float(entry.get("gain", 1.0)) / 32768)
        banks[entry["layer"]].append(Loop(entry["rpm"], rate, samples))

    if not banks["on"]:
        raise ValueError(f"No acceleration loops in {folder.name}")
    for bank in banks.values():
        bank.sort(key=lambda loop: loop.rpm)
        if len(set(loop.rpm for loop in bank)) != len(bank):
            raise ValueError(f"Duplicate loop RPM in {folder.name}")
    return banks


def render_bank(bank, rpm, sample_rate):
    centers = np.asarray([loop.rpm for loop in bank])
    high = np.minimum(np.searchsorted(centers, rpm, side="right"), len(bank) - 1)
    low = np.clip(high - 1, 0, len(bank) - 1)
    gap = centers[high] - centers[low]
    blend = np.clip((rpm - centers[low]) / np.maximum(gap, 1), 0, 1)
    blend = np.where(gap > 0, blend, 0)
    lower_level, upper_level = np.cos(blend * np.pi / 2), np.sin(blend * np.pi / 2)
    signal = np.zeros((len(rpm), 2), dtype=np.float32)
    for index, loop in enumerate(bank):
        level = np.where(low == index, lower_level, 0) + np.where(high == index, upper_level, 0)
        if not np.any(level):
            continue
        speed = np.clip(rpm / loop.rpm, 0.68, 1.45) * (loop.rate / sample_rate)
        position = np.cumsum(speed)
        start = position.astype(np.int64)
        fraction = (position - start)[:, None]
        length = len(loop.samples)
        samples = (1 - fraction) * loop.samples[start % length] + fraction * loop.samples[(start + 1) % length]
        signal += samples * level[:, None]
    return signal


def render(loops, rpm, load, sample_rate=SAMPLE_RATE):
    rpm, load = np.asarray(rpm, dtype=float), np.asarray(load, dtype=float)
    if rpm.ndim != 1 or rpm.shape != load.shape or rpm.size == 0 or not np.isfinite(rpm).all() or not np.isfinite(load).all():
        raise ValueError("RPM and load must be equally sized finite one-dimensional arrays")
    on = render_bank(loops["on"], rpm, sample_rate)
    if loops["off"]:
        off = render_bank(loops["off"], rpm, sample_rate)
        measured_range = np.clip((rpm - loops["off"][0].rpm + 350) / 350, 0, 1)
        off_level = (1 - np.clip(load, 0, 1)) * measured_range
        blend = off_level[:, None] * np.pi / 2
        signal = on * np.cos(blend) + off * np.sin(blend)
    else:
        signal = on
    signal *= (0.37 + 0.63 * np.clip(load, 0, 1))[:, None]
    envelope_size = min(int(sample_rate * 0.12), len(rpm) // 2)
    if envelope_size:
        envelope = np.linspace(0, 1, envelope_size)[:, None]
        signal[:envelope_size] *= envelope
        signal[-envelope_size:] *= envelope[::-1]
    peak = np.max(np.abs(signal))
    rms = np.sqrt(np.mean(signal ** 2))
    if peak > 0:
        signal *= min(0.72 / peak, 0.14 / rms)
    return signal


def write_preview(folder, destination):
    time = np.arange(8 * SAMPLE_RATE) / SAMPLE_RATE
    stops = [0, 0.7, 1.7, 3.3, 4.8, 5.25, 6.5, 8]
    rpm = np.interp(time, stops, [1000, 1000, 2150, 3950, 5600, 5300, 3300, 1100])
    load = np.interp(time, stops, [0.08, 0.12, 0.72, 0.88, 1, 0.04, 0.02, 0.07])
    signal = render(load_pack(folder), rpm, load)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(destination), "wb") as wav:
        wav.setparams((2, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(np.round(signal * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio_root", type=Path)
    args = parser.parse_args()
    packs = sorted(folder for folder in args.audio_root.iterdir() if (folder / "manifest.json").is_file())
    if not packs:
        parser.exit(1, "No sound-pack manifests found\n")
    for folder in packs:
        destination = args.audio_root / "previews" / (folder.name + ".wav")
        write_preview(folder, destination)
        print(destination)


if __name__ == "__main__":
    main()
