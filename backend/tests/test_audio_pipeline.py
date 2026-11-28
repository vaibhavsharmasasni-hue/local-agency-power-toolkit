"""Tests for T-07: Real-Time Audio Integration.

Covers:
- Audio session lifecycle
- Turn-taking between caller and agent
- Conversation interruption handling
- Context persistence across turns
- Cancellation and silence/timeout handling
- Audio failure recovery with text fallback
- Latency instrumentation per pipeline stage

All simulation-only. No live audio.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.telephony.audio_pipeline import (
    AudioPipeline,
    AudioSession,
    AudioPipelineResult,
)
from app.services.telephony.mock_provider import MockTelephonyProvider
from app.services.voice.kilo_improvements import VoiceConfig


class TestAudioSessionLifecycle:
    """Test audio session creation and lifecycle."""

    @pytest.mark.asyncio
    async def test_create_session(self):
        """Audio session can be created."""
        pipeline = AudioPipeline(tenant_id="tenant-1")

        session = await pipeline.create_session(call_id="call-1")

        assert session.session_id != ""
        assert session.call_id == "call-1"
        assert session.tenant_id == "tenant-1"
        assert session.state == "ACTIVE"
        assert session.turn_count == 0

    @pytest.mark.asyncio
    async def test_get_session(self):
        """Session can be retrieved by ID."""
        pipeline = AudioPipeline(tenant_id="tenant-1")

        session = await pipeline.create_session(call_id="call-1")
        retrieved = pipeline.get_session(session.session_id)

        assert retrieved is not None
        assert retrieved.session_id == session.session_id

    @pytest.mark.asyncio
    async def test_get_nonexistent_session(self):
        """Non-existent session returns None."""
        pipeline = AudioPipeline(tenant_id="tenant-1")

        result = pipeline.get_session("nonexistent")
        assert result is None


class TestAudioTurnProcessing:
    """Test audio turn processing through the pipeline."""

    @pytest.mark.asyncio
    async def test_process_audio_turn(self):
        """Complete audio turn: STT → intent → response → TTS."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09" * 20,  # 200 bytes
        )

        assert result.success is True
        assert result.session_id == session.session_id
        assert result.turn_number == 1
        assert result.user_transcript != ""
        assert result.agent_response != ""
        assert result.latency_ms > 0
        assert result.stt_latency_ms > 0
        assert result.intent_latency_ms > 0
        assert result.tts_latency_ms > 0

    @pytest.mark.asyncio
    async def test_silence_handling(self):
        """Empty audio (silence) produces no transcript."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"",  # Empty = silence
        )

        assert result.success is True
        assert result.user_transcript == ""
        assert result.agent_response == ""

    @pytest.mark.asyncio
    async def test_turn_taking_persists_context(self):
        """Multiple turns accumulate transcript and context."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        # First turn
        result1 = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09" * 20,
        )
        assert result1.turn_number == 1
        assert result1.user_transcript != ""

        # Second turn
        result2 = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09" * 20,
        )
        assert result2.turn_number == 2
        assert result2.user_transcript != ""

        # Verify transcript has both turns
        transcript = pipeline.get_transcript(session.session_id)
        assert len(transcript) >= 4  # 2 caller + 2 agent turns


class TestInterruption:
    """Test conversation interruption handling."""

    @pytest.mark.asyncio
    async def test_interruption_yields_to_caller(self):
        """Interruption marks the turn as interrupted."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.handle_interruption(session.session_id)

        assert result.success is True
        assert result.interrupted is True
        assert "Interruption handled" in result.message


class TestCancellation:
    """Test session cancellation."""

    @pytest.mark.asyncio
    async def test_cancel_session(self):
        """Session can be cancelled."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.cancel_session(session.session_id)

        assert result.success is True
        assert result.cancelled is True

        # Cancelled session rejects new turns
        turn_result = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a",
        )
        assert turn_result.success is False
        assert turn_result.cancelled is True


class TestSilenceTimeout:
    """Test silence and timeout handling."""

    @pytest.mark.asyncio
    async def test_short_silence(self):
        """Short silence doesn't end session."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.handle_silence(session.session_id, 1000)

        assert result.success is True
        assert "Silence detected" in result.message

    @pytest.mark.asyncio
    async def test_long_silence_timeout(self):
        """Long silence (5s+) triggers timeout."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        result = await pipeline.handle_silence(session.session_id, 5000)

        assert result.success is True
        assert "timeout" in result.message.lower()


class TestMetrics:
    """Test latency instrumentation."""

    @pytest.mark.asyncio
    async def test_latency_metrics_recorded(self):
        """Pipeline records latency metrics per stage."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a",
        )

        summary = pipeline.get_metrics_summary()
        assert "sample_count" in summary
        assert summary["sample_count"] >= 1
        assert "latency" in summary
        assert "avg_total_ms" in summary["latency"]

    @pytest.mark.asyncio
    async def test_fallback_on_tts_failure(self):
        """TTS failure triggers text fallback."""
        pipeline = AudioPipeline(tenant_id="tenant-1")
        session = await pipeline.create_session(call_id="call-1")

        # Force TTS failure by using text that hashes to 0
        # We'll monkeypatch _tts to always fail
        original_tts = pipeline._tts
        pipeline._tts = lambda text, lang: asyncio.sleep(0) or False

        result = await pipeline.process_audio_turn(
            session.session_id,
            audio_bytes=b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09" * 20,
        )

        assert result.success is True  # Still succeeds with fallback
        assert result.fallback_used is True
        assert result.audio_output_available is False

        # Restore
        pipeline._tts = original_tts

