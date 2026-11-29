#!/usr/bin/env python3
"""End-to-end test of the voice pipeline: STT -> Sales Expert -> TTS"""
from faster_whisper import WhisperModel
from piper import PiperVoice
import soundfile as sf
import io
import numpy as np
import time
import os
import sys

# Use local paths (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from app.api.v1.voice import _detect_intent, _generate_response

# Load STT model
model_dir = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-tiny")
model_dir = os.path.abspath(model_dir)
stt_model = WhisperModel(model_dir, device='cpu', compute_type='int8', local_files_only=True)

# Load TTS models
en_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "en_US-lessac-medium.onnx")
hi_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "hi_IN-priyamvada-medium.onnx")
en_voice = PiperVoice.load(en_voice_path)
hi_voice = PiperVoice.load(hi_voice_path)

print("=== Phase 4: Real Sales Conversation Pipeline Test ===\n")

# Test case 1: English discovery
print("--- Test 1: English Customer Discovery ---")
audio_en_path = os.path.join(base_dir, "voice_engine", "test_audio", "english_test.wav")
audio_en, sr_en = sf.read(audio_en_path)
if len(audio_en.shape) > 1:
    audio_en = audio_en.mean(axis=1)

start = time.perf_counter()
segments, info = stt_model.transcribe(audio_en, language='en', beam_size=1)
transcript_en = " ".join([s.text.strip() for s in segments])
stt_time = time.perf_counter() - start
safe_transcript_en = transcript_en.encode('ascii', errors='replace').decode()
print(f'STT: "{safe_transcript_en}" ({stt_time*1000:.1f}ms)')

intent = _detect_intent(transcript_en)
print(f'Intent: {intent}')

context = {
    "opportunity_context_id": "test-opp-001",
    "candidate_id": "cand-001",
    "readiness_state": "DISCOVERY_ACTIVE"
}

result = _generate_response(intent, transcript_en, context, info.language)
safe_response = result["response_text"].encode('ascii', errors='replace').decode()
print(f'Response: "{safe_response}"')
print(f'Guardrails: {result["guardrails_applied"]}')
print(f'Next step: {result["next_step"]}')

# Synthesize response
start_tts = time.perf_counter()
audio_chunks = list(en_voice.synthesize(result["response_text"]))
audio_arr = np.concatenate([chunk.audio_float_array for chunk in audio_chunks])
tts_time = time.perf_counter() - start_tts
print(f'TTS: {len(audio_arr)} samples at {en_voice.config.sample_rate}Hz ({tts_time*1000:.1f}ms)')

# Test case 2: Hindi discovery
print("\n--- Test 2: Hindi Customer Discovery ---")
audio_hi_path = os.path.join(base_dir, "voice_engine", "test_audio", "hindi_test.wav")
audio_hi, sr_hi = sf.read(audio_hi_path)
if len(audio_hi.shape) > 1:
    audio_hi = audio_hi.mean(axis=1)

start = time.perf_counter()
segments_hi, info_hi = stt_model.transcribe(audio_hi, language='hi', beam_size=1)
transcript_hi = " ".join([s.text.strip() for s in segments_hi])
stt_time_hi = time.perf_counter() - start
safe_transcript_hi = transcript_hi.encode('ascii', errors='replace').decode()
print(f'STT: "{safe_transcript_hi}" ({stt_time_hi*1000:.1f}ms)')

intent_hi = _detect_intent(transcript_hi)
print(f'Intent: {intent_hi}')

result_hi = _generate_response(intent_hi, transcript_hi, context, info_hi.language)
safe_response_hi = result_hi["response_text"].encode('ascii', errors='replace').decode()
print(f'Response: "{safe_response_hi}"')
print(f'Response lang: {result_hi["response_lang"]}')

# Synthesize Hindi response
start_tts_hi = time.perf_counter()
audio_chunks_hi = list(hi_voice.synthesize(result_hi["response_text"]))
audio_arr_hi = np.concatenate([chunk.audio_float_array for chunk in audio_chunks_hi])
tts_time_hi = time.perf_counter() - start_tts_hi
print(f'TTS: {len(audio_arr_hi)} samples at {hi_voice.config.sample_rate}Hz ({tts_time_hi*1000:.1f}ms)')

# Save test outputs
en_response_path = os.path.join(base_dir, "voice_engine", "test_audio", "en_response.wav")
hi_response_path = os.path.join(base_dir, "voice_engine", "test_audio", "hi_response.wav")
sf.write(en_response_path, audio_arr, en_voice.config.sample_rate)
sf.write(hi_response_path, audio_arr_hi, hi_voice.config.sample_rate)
print(f"\nSaved: en_response.wav ({len(audio_arr)} samples)")
print(f'Saved: hi_response.wav ({len(audio_arr_hi)} samples)')
print("\n=== Pipeline Test Complete ===")