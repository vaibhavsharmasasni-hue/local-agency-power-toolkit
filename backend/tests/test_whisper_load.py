#!/usr/bin/env python3
"""
Test faster-whisper model loading from local voice_engine/stt_models directory.
"""
from faster_whisper import WhisperModel
import time
import os

# Use local model directory (sandbox-compatible)
model_dir = os.path.join(os.path.dirname(__file__), "..", "..", "voice_engine", "stt_models", "faster-whisper-tiny")
model_dir = os.path.abspath(model_dir)

print(f'Model dir: {model_dir}')
print(f'Model dir exists: {os.path.exists(model_dir)}')
if os.path.exists(model_dir):
    print(f'Files: {os.listdir(model_dir)}')

start = time.perf_counter()
model = WhisperModel(model_dir, device='cpu', compute_type='int8', local_files_only=True)
load_time = time.perf_counter() - start
print(f'Model loaded in {load_time:.2f}s')
print(f'Model type: {type(model)}')
print(f'Model is available: True')