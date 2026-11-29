#!/usr/bin/env python3
"""
Phase 2 Benchmark: Compare Tiny, Base, and Small models.
"""
from faster_whisper import WhisperModel
import time
import os
import soundfile as sf

# Use local paths (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
stt_models_dir = os.path.join(base_dir, "voice_engine", "stt_models")

model_paths = {
    "tiny": os.path.join(stt_models_dir, "faster-whisper-tiny"),
    "base": os.path.join(stt_models_dir, "faster-whisper-base"),
    "small": os.path.join(stt_models_dir, "faster-whisper-small")
}

# Use a test audio
test_audio = os.path.join(base_dir, "voice_engine", "test_audio", "english_test.wav")
audio, sr = sf.read(test_audio)
if len(audio.shape) > 1: audio = audio.mean(axis=1)

print(f"Comparing STT models on {test_audio} (duration: {len(audio)/sr:.2f}s)\n")

for name, path in model_paths.items():
    print(f"Loading {name} model...")
    model = WhisperModel(path, device='cpu', compute_type='int8', local_files_only=True)

    start = time.perf_counter()
    segments, _ = model.transcribe(audio, beam_size=1)
    transcript = " ".join([s.text.strip() for s in segments])
    latency = time.perf_counter() - start

    print(f"  Transcript: \"{transcript[:50]}...\"")
    print(f"  Latency: {latency*1000:.1f}ms")
    print(f"  RTF: {latency / (len(audio)/sr):.3f}\n")
