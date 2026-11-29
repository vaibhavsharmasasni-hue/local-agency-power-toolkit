#!/usr/bin/env python3
"""Debug intent detection with small model transcripts"""
from faster_whisper import WhisperModel
from piper import PiperVoice
import numpy as np
import sys
import os

# Use local paths (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(base_dir, 'backend'))
from app.api.v1.voice import _detect_intent

# Load STT model (Small model - local directory)
model_dir = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-small")
model_dir = os.path.abspath(model_dir)
stt_model = WhisperModel(model_dir, device='cpu', compute_type='int8', local_files_only=True)

# Load TTS models
hi_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "hi_IN-priyamvada-medium.onnx")
en_voice_path = os.path.join(base_dir, "voice_engine", "tts_models", "en_US-lessac-medium.onnx")
hi_voice = PiperVoice.load(hi_voice_path)
en_voice = PiperVoice.load(en_voice_path)

def synthesize_audio(text, lang):
    voice = en_voice if lang.startswith('en') else hi_voice
    audio_chunks = list(voice.synthesize(text))
    audio_arr = np.concatenate([chunk.audio_float_array for chunk in audio_chunks])
    return audio_arr

# Test cases that failed
test_cases = [
    {"text": "नमस्ते, मुझे पेरोल सिस्टम चाहिए", "lang": "hi", "expected": "discovery"},
    {"text": "हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए", "lang": "hi", "expected": "discovery"},
    {"text": "यह बहुत महंगा है", "lang": "hi", "expected": "objection"},
    {"text": "कृपया एक प्रस्ताव बनाएं", "lang": "hi", "expected": "proposal"},
    {"text": "Hello, mujhe payroll system chahiye", "lang": "hi-en", "expected": "discovery"},
    {"text": "Humare paas 100 employees hain aur humein automated payroll chahiye", "lang": "hi-en", "expected": "discovery"},
    {"text": "Yeh bahut mehnga hai, humein discount chahiye", "lang": "hi-en", "expected": "objection"},
    {"text": "Kya aap 20% discount de sakte hain?", "lang": "hi-en", "expected": "negotiation"},
]

for tc in test_cases:
    audio = synthesize_audio(tc["text"], tc["lang"])
    stt_lang = "en" if tc["lang"] == "hi-en" else tc["lang"]
    segments, info = stt_model.transcribe(audio, language=stt_lang, beam_size=1)
    transcript = " ".join([s.text.strip() for s in segments])
    intent = _detect_intent(transcript)

    safe_orig = tc['text'].encode('ascii', errors='replace').decode()
    safe_transcript = transcript.encode('ascii', errors='replace').decode()
    print(f"Original: {safe_orig}")
    print(f"Expected Intent: {tc['expected']}")
    print(f"STT Transcript: '{safe_transcript}' (lang={info.language})")
    print(f"Detected Intent: {intent}")
    print(f"Lowercased: '{safe_transcript.lower()}'")
    print("-" * 60)