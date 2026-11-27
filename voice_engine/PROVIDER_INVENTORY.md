# Voice Provider Inventory and Commercial License Gate — Phase 1

## Installed Packages

| Package | Version | Status | Notes |
|---------|---------|--------|-------|
| faster-whisper | 1.2.1 | INSTALLED | OpenAI Whisper implementation via faster-whisper (MIT licensed) |
| onnxruntime | 1.31.0 | INSTALLED | ONNX Runtime for model inference (MIT licensed) |
| numpy | 2.2.6 | INSTALLED | Numerical computing (BSD licensed) |
| scipy | 1.18.1 | INSTALLED | Scientific computing (BSD licensed) |
| piper-tts | NOT INSTALLED | MISSING | Python package not installed; ONNX model files present |
| pydub | NOT INSTALLED | MISSING | Audio manipulation (MIT licensed) |
| soundfile | NOT INSTALLED | MISSING | Audio file I/O (BSD licensed) |

## Model Files

### STT Models (`voice_engine/stt_models/`)
| File | Status | Notes |
|------|--------|-------|
| (none) | EMPTY | No Whisper model files present. faster-whisper is installed but no model weights are cached locally. Models must be downloaded (requires network access and user authorization). |

### TTS Models (`voice_engine/tts_models/`)
| File | Size | Dataset | License Status |
|------|------|---------|----------------|
| `en_US-lessac-medium.onnx` | 63,201,294 bytes | lessac | Needs verification — lessac dataset license to be confirmed |
| `en_US-lessac-medium.onnx.json` | 4,885 bytes | lessac | Config file for English voice |
| `hi_IN-priyamvada-medium.onnx` | 63,516,050 bytes | priyamvada | **NOT CLEARED — CC BY-NC-SA 4.0 (Non-Commercial)** |
| `hi_IN-priyamvada-medium.onnx.json` | 4,973 bytes | priyamvada | Config file for Hindi voice |

## Commercial License Assessment

### hi_IN-priyamvada-medium (Hindi TTS)
- **Dataset:** priyamvada
- **License:** CC BY-NC-SA 4.0 (Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International)
- **Commercial Status:** **NOT CLEARED** — Non-Commercial clause prohibits commercial use
- **Reference:** https://huggingface.co/rhasspy/piper-voices/blob/main/hi/hi_IN/priyamvada/medium/MODEL_CARD
- **Usage:** Restricted to isolated internal evaluation only. Must NOT be configured as an approved commercial voice.

### en_US-lessac-medium (English TTS)
- **Dataset:** lessac
- **License:** Needs verification — lessac dataset (CMU Arctic / lessac) typically has permissive terms but must be confirmed
- **Commercial Status:** PENDING VERIFICATION

## Test Audio Files

| File | Size | Language | Purpose |
|------|------|----------|---------|
| `english_test.wav` | 119,852 bytes | English | STT/TTS test fixture |
| `hindi_test.wav` | 124,972 bytes | Hindi | STT/TTS test fixture |

## Authorization Decision

- **No additional dependencies will be installed** without explicit user authorization
- **No models will be downloaded** without explicit user authorization
- **hi_IN-priyamvada Hindi voice is restricted to evaluation only** — commercial license NOT CLEARED
- **en_US-lessac English voice** — pending license verification; usable for evaluation pending confirmation
- **STT faster-whisper models** — not present locally; require download authorization

## Allowed Independent Work (No Authorization Needed)

All backend API endpoints, frontend components, test fixtures, evaluation schemas, documentation, and negative/positive test cases can be implemented without downloading models or installing additional packages. The voice engine code already enforces fail-closed behavior: if a model file is missing, `is_available()` returns `False` and the system falls back to text-only mode.
