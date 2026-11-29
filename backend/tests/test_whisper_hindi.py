from faster_whisper import WhisperModel
import soundfile as sf
import time
import os

# Use local paths (sandbox-compatible)
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Test tiny vs base model for Hindi
model_dir_tiny = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-tiny")
model_dir_base = os.path.join(base_dir, "voice_engine", "stt_models", "faster-whisper-base")

audio_hi_path = os.path.join(base_dir, "voice_engine", "test_audio", "hindi_test.wav")
audio_hi, sr_hi = sf.read(audio_hi_path)
if len(audio_hi.shape) > 1:
    audio_hi = audio_hi.mean(axis=1)

print("=== Hindi Transcription: Tiny vs Base Model ===\n")

# Tiny model
model_tiny = WhisperModel(model_dir_tiny, device='cpu', compute_type='int8', local_files_only=True)
start = time.perf_counter()
segments_tiny, info_tiny = model_tiny.transcribe(audio_hi, language='hi', beam_size=1)
transcript_tiny = " ".join([s.text.strip() for s in segments_tiny])
time_tiny = time.perf_counter() - start
print(f"Tiny model:")
print(f"  Transcription: \"{transcript_tiny}\"")
print(f"  Language: {info_tiny.language} (prob: {info_tiny.language_probability:.2f})")
print(f"  Latency: {time_tiny*1000:.1f} ms")

# Base model
model_base = WhisperModel(model_dir_base, device='cpu', compute_type='int8', local_files_only=True)
start = time.perf_counter()
segments_base, info_base = model_base.transcribe(audio_hi, language='hi', beam_size=1)
transcript_base = " ".join([s.text.strip() for s in segments_base])
time_base = time.perf_counter() - start
print(f"\nBase model:")
print(f"  Transcription: \"{transcript_base}\"")
print(f"  Language: {info_base.language} (prob: {info_base.language_probability:.2f})")
print(f"  Latency: {time_base*1000:.1f} ms")

print(f"\nImprovement: {time_tiny/time_base:.1f}x faster with base model")