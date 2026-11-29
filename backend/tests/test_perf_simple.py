#!/usr/bin/env python3
"""Simple performance test."""

import os
import sys
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_DIR = os.path.join(REPO_ROOT, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.voice.engine import VoiceEngineManager

engine = VoiceEngineManager()
print("Engine created")

# Simple test
test_files = []
eval_dir = os.path.join(REPO_ROOT, "voice_engine", "eval_audio")
for fname in sorted(os.listdir(eval_dir)):
    if fname.endswith(".wav") and fname.startswith("en_"):
        test_files.append(os.path.join(eval_dir, fname))
        break

if test_files:
    with open(test_files[0], "rb") as f:
        audio = f.read()
    print(f"Audio size: {len(audio)} bytes")

    start = time.perf_counter()
    res = engine.transcribe_multilingual(audio, language="en-US")
    elapsed = (time.perf_counter() - start) * 1000
    print(f"STT: {elapsed:.1f}ms - {res.get('text', '')[:50]}")

    start = time.perf_counter()
    tts = engine.tts.synthesize("Hello world", language="en-US")
    elapsed = (time.perf_counter() - start) * 1000
    print(f"TTS: {elapsed:.1f}ms - {len(tts.get('audio_base64', ''))} chars")

print("Done")