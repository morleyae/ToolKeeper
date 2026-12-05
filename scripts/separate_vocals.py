#!/usr/bin/env python3
"""Separate a WAV file into vocals and instrumental stems with Demucs."""

import json
import shutil
import sys
import tempfile
from pathlib import Path


def fail(message):
    print("TK_PROGRESS:Failed: " + message, file=sys.stderr)
    print(json.dumps({"error": message}))
    raise SystemExit(1)


def find_stem(output_dir, stem_name):
    matches = list(output_dir.rglob(stem_name + ".wav"))
    if matches:
        return matches[0]
    matches = list(output_dir.rglob(stem_name + ".flac"))
    if matches:
        return matches[0]
    matches = list(output_dir.rglob(stem_name + ".mp3"))
    if matches:
        return matches[0]
    return None


def main():
    if len(sys.argv) < 3:
        fail("Usage: separate_vocals.py INPUT.wav OUTPUT_DIR [MODEL]")

    input_path = Path(sys.argv[1]).expanduser().resolve()
    output_dir = Path(sys.argv[2]).expanduser().resolve()
    model = sys.argv[3] if len(sys.argv) > 3 else "htdemucs"

    if not input_path.is_file():
        fail("Input audio file was not found.")

    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        import demucs.separate
        import soundfile as sf
        import torch
        import torchaudio

        def soundfile_load(uri, frame_offset=0, num_frames=-1, normalize=True,
                           channels_first=True, format=None, buffer_size=4096,
                           backend=None):
            frames = -1 if num_frames is None or num_frames < 0 else num_frames
            data, sample_rate = sf.read(
                str(uri), start=int(frame_offset), frames=frames,
                dtype="float32", always_2d=True,
            )
            waveform = torch.from_numpy(data.T)
            if channels_first is False:
                waveform = waveform.T
            return waveform, sample_rate

        def soundfile_save(uri, src, sample_rate, channels_first=True,
                           format=None, encoding=None, bits_per_sample=None,
                           buffer_size=4096, backend=None):
            if not isinstance(src, torch.Tensor):
                raise TypeError("audio waveform must be a torch.Tensor")
            data = src.detach().cpu().numpy()
            if channels_first:
                data = data.T
            output_format = str(format).lower() if format else None
            if output_format not in ("wav", "flac", "ogg"):
                suffix = Path(str(uri)).suffix.lower().lstrip(".")
                output_format = suffix if suffix in ("wav", "flac", "ogg") else "wav"
            if output_format == "wav":
                sf.write(str(uri), data, int(sample_rate), subtype="PCM_16", format="WAV")
            elif output_format == "flac":
                sf.write(str(uri), data, int(sample_rate), subtype="PCM_16", format="FLAC")
            else:
                sf.write(str(uri), data, int(sample_rate), format="OGG")

        torchaudio.load = soundfile_load
        torchaudio.save = soundfile_save
    except Exception as exc:
        fail("Demucs or its audio backend is not installed in this Python environment: " + str(exc))

    print("TK_PROGRESS:Loading vocal separation model " + model + "...", file=sys.stderr)

    temp_root = Path(tempfile.mkdtemp(prefix="toolkeeper-demucs-", dir=str(output_dir)))
    argv = [
        "-n", model,
        "-o", str(temp_root),
        str(input_path),
    ]

    try:
        demucs.separate.main(argv)
    except SystemExit as exc:
        if exc.code not in (0, None):
            fail("Demucs exited with code " + str(exc.code) + ".")
    except Exception as exc:
        fail("Demucs could not separate the audio: " + str(exc))

    print("TK_PROGRESS:Copying separated stems...", file=sys.stderr)

    vocals_source = find_stem(temp_root, "vocals")
    drums_source = find_stem(temp_root, "drums")
    bass_source = find_stem(temp_root, "bass")
    other_source = find_stem(temp_root, "other")
    if vocals_source is None:
        fail("Demucs finished but the vocals stem was missing.")
    if drums_source is None or bass_source is None or other_source is None:
        fail("Demucs finished but one or more background stems were missing.")

    vocals_output = output_dir / "vocals.wav"
    instrumental_output = output_dir / "instrumental.wav"

    try:
        shutil.copy2(str(vocals_source), str(vocals_output))
        import numpy as np
        mixed = None
        sample_rate = None
        for stem_source in (drums_source, bass_source, other_source):
            stem_audio, stem_rate = sf.read(str(stem_source), dtype="float32", always_2d=True)
            if sample_rate is None:
                sample_rate = stem_rate
                mixed = stem_audio.copy()
            else:
                if len(stem_audio) > len(mixed):
                    mixed = np.pad(mixed, ((0, len(stem_audio) - len(mixed)), (0, 0)))
                elif len(stem_audio) < len(mixed):
                    stem_audio = np.pad(stem_audio, ((0, len(mixed) - len(stem_audio)), (0, 0)))
                mixed += stem_audio
        peak = float(np.max(np.abs(mixed)))
        if peak > 0:
            mixed *= min(1.0, 0.98 / peak)
        sf.write(str(instrumental_output), mixed, sample_rate, subtype="PCM_16", format="WAV")
    except Exception as exc:
        fail("Could not copy separated stems: " + str(exc))
    finally:
        try:
            shutil.rmtree(temp_root)
        except Exception:
            pass

    print(json.dumps({
        "vocals": str(vocals_output),
        "instrumental": str(instrumental_output),
        "model": model,
    }))


if __name__ == "__main__":
    main()
