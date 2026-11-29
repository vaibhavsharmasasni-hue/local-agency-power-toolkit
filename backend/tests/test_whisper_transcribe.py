#!/usr/bin/env python3
"""
Test faster-whisper transcription from local voice_engine/stt_models directory.
"""
from faster_whisper import WhisperModel
import time
import os
import numpy as np
import soundfile as sf

# Use local model directory (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
model_dir = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-tiny")
model_dir = os.path.abspath(model_dir)

model = WhisperModel(model_dir, device='cpu', compute_type='int8', local_files_only=True)

# Test English audio using soundfile to load
test_audio = os.path.join(base_dir, "voice_engine", "test_audio", "english_test.wav")
print(f'Test file exists: {os.path.exists(test_audio)}')
print(f'Test file size: {os.path.getsize(test_audio)} bytes')

# Load audio with soundfile
audio, sr = sf.read(test_audio)
print(f'Audio shape: {audio.shape}, Sample rate: {sr}, Dtype: {audio.dtype}')

# Convert to mono if stereo
if len(audio.shape) > 1:
    audio = audio.mean(axis=1)
print(f'Mono audio shape: {audio.shape}')

start = time.perf_counter()
segments, info = model.transcribe(audio, language='en', beam_size=1)
transcription = " ".join([s.text.strip() for s in segments])
elapsed = time.perf_counter() - start

print(f'\n=== English Transcription ===')
print(f'Detected language: {info.language} (prob: {info.language_probability:.2f})')
print(f'Transcription: "{transcription}"')
print(f'STT latency: {elapsed*1000:.1f} ms')
print(f'Audio duration: {info.duration:.1f} s')
print(f'Real-time factor: {elapsed/info.duration:.2f}x')

# Test Hindi audio
test_audio_hi = os.path.join(base_dir, "voice_engine", "test_audio", "hindi_test.wav")
print(f'\nHindi test file exists: {os.path.exists(test_audio_hi)}')
print(f'Hindi test file size: {os.path.getsize(test_audio_hi)} bytes')

audio_hi, sr_hi = sf.read(test_audio_hi)
if len(audio_hi.shape) > 1:
    audio_hi = audio_hi.mean(axis=1)

start = time.perf_counter()
segments_hi, info_hi = model.transcribe(audio_hi, language='hi', beam_size=1)
transcription_hi = " ".join([s.text.strip() for s in segments_hi])
elapsed_hi = time.perf_counter() - start

print(f'\n=== Hindi Transcription ===')
print(f'Detected language: {info_hi.language} (prob: {info_hi.language_probability:.2f})')
print(f'Transcription: "{transcription_hi}"')
print(f'STT latency: {elapsed_hi*1000:.1f} ms')
print(f'Audio duration: {info_hi.duration:.1f} s')
print(f'Real-time factor: {elapsed_hi/info_hi.duration:.2f}x')