"""Phase 5 — Genuine Authenticated Multi-Turn Audio Workflow & Performance Tests.

Exercises the complete offline audio pipeline end-to-end:
Audio WAV input -> /api/v1/voice/process-audio (faster-whisper-small STT + VAD)
-> multilingual normalization -> Sales Expert deterministic intelligence
-> local Piper TTS synthesis -> WAV base64 playback payload
-> persisted conversation memory (/api/v1/voice/conversation/{opportunity_context_id}).

Covers:
A. Hindi customer multi-turn conversation (discovery -> matching -> objection -> escalation)
B. Hinglish customer multi-turn conversation (discovery -> matching -> objection -> negotiation)
C. English customer multi-turn conversation (discovery -> pricing -> negotiation >15% -> proposal)
D. Duplicate transcript prevention, interruption/cancellation (/voice/cancel),
   and confidence-aware uncertain commercial figure clarification.
"""

from __future__ import annotations

import base64
import io
import os
import time
import uuid
from typing import Tuple

import soundfile as sf
from fastapi.testclient import TestClient

from app.api import deps
from app.core.config import settings
from app.crud.client_company import client_company
from app.crud.prospect_company import prospect_company
from app.crud.research_candidate import research_candidate
from app.crud.research_job import research_job
from app.crud.sales_opportunity import sales_opportunity_context
from app.main import create_app
from app.schemas import ClientCompanyCreate, ProspectCompanyCreate
from app.schemas.research_candidate import ResearchCandidateCreate
from app.schemas.research_job import ResearchJobCreate
from app.schemas.sales_expert import SalesOpportunityContextCreate
from app.services.voice.multilingual import assess_stt_confidence

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EVAL_AUDIO_DIR = os.path.join(REPO_ROOT, "voice_engine", "eval_audio")


def _make_authenticated_client(db_session) -> Tuple[TestClient, bool, str, str]:
    """Create authenticated TestClient with a real persisted SalesOpportunityContext."""
    original_bootstrap = settings.bootstrap_enabled
    settings.bootstrap_enabled = True
    app = create_app()
    client = TestClient(app)
    client.cookies.set("reviewer_csrf", "test-csrf-token")

    _orig_post = client.post

    def _with_csrf(url, *args, **kwargs):
        headers = dict(kwargs.get("headers", {}))
        headers["x-csrf-token"] = "test-csrf-token"
        kwargs["headers"] = headers
        return _orig_post(url, *args, **kwargs)

    client.post = _with_csrf

    uid = uuid.uuid4().hex[:8]
    cc = client_company.create(
        db_session,
        obj_in=ClientCompanyCreate(
            name=f"Voice QA Tenant {uid}",
            industry="HR & Payroll SaaS",
        ),
    )
    pc = prospect_company.create(
        db_session,
        obj_in=ProspectCompanyCreate(
            name=f"Voice QA Prospect {uid}",
            domain=f"voiceqa-{uid}.example.com",
            client_company_id=cc.id,
        ),
        client_company_id=cc.id,
    )
    rj = research_job.create(
        db_session,
        obj_in=ResearchJobCreate(
            name=f"Voice QA Job {uid}",
            target_industry="Manufacturing",
            client_company_id=cc.id,
        ),
        client_company_id=cc.id,
    )
    rc = research_candidate.create(
        db_session,
        obj_in=ResearchCandidateCreate(
            research_job_id=rj.id,
            company_name=f"Voice QA Candidate {uid}",
            domain=f"cand-{uid}.example.com",
            client_company_id=cc.id,
        ),
        client_company_id=cc.id,
        extra={"research_job_id": rj.id},
    )
    ctx = sales_opportunity_context.create(
        db_session,
        obj_in=SalesOpportunityContextCreate(
            candidate_id=rc.id,
            research_job_id=rj.id,
            company_name=f"Voice QA Candidate {uid}",
            readiness_state="INTERNAL_PREPARATION_ALLOWED",
            authorization_level="INTERNAL_PREP",
            crm_import_approved=True,
            prospect_id=pc.id,
        ),
        client_company_id=cc.id,
    )
    tenant_id = cc.id
    opp_id = ctx.id

    client.app.dependency_overrides[deps.get_db] = lambda: db_session
    client.app.dependency_overrides[deps.review_permission] = lambda: {
        "reviewer_id": "test-reviewer",
        "client_company_id": tenant_id,
        "username": "test-reviewer",
        "role": "reviewer",
        "permissions": ["REVIEW_CANDIDATE", "VIEW_RESEARCH"],
    }
    client.app.dependency_overrides[deps.get_current_client_id] = lambda: tenant_id

    return client, original_bootstrap, tenant_id, opp_id


def _close_client(client: TestClient, original_bootstrap: bool) -> None:
    settings.bootstrap_enabled = original_bootstrap
    client.app.dependency_overrides.clear()


def _send_audio_turn(
    client: TestClient, wav_name: str, language: str, opp_id: str
) -> dict:
    wav_path = os.path.join(EVAL_AUDIO_DIR, wav_name)
    with open(wav_path, "rb") as f:
        wav_bytes = f.read()
    resp = client.post(
        f"/api/v1/voice/process-audio?language={language}&opportunity_context_id={opp_id}&synthesize_response=true",
        files={"audio": (wav_name, io.BytesIO(wav_bytes), "audio/wav")},
    )
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    return resp.json()


def _verify_wav_b64(audio_b64: str) -> float:
    raw = base64.b64decode(audio_b64)
    arr, sr = sf.read(io.BytesIO(raw), dtype="float32")
    assert sr > 0 and len(arr) > 0
    return len(arr) / sr


def test_hindi_multiturn_audio_conversation(db_session) -> None:
    """Conversation A: Hindi customer (discovery -> matching -> objection -> escalation)."""
    client, orig, _tenant, opp_id = _make_authenticated_client(db_session)
    try:
        turns = [
            ("hi_01.wav", "hi-IN", "discovery"),
            ("hi_03.wav", "hi-IN", "matching"),
            ("hi_05.wav", "hi-IN", "objection"),
            ("hi_09.wav", "hi-IN", "escalation"),
        ]
        for wav_name, lang, expected_intent in turns:
            data = _send_audio_turn(client, wav_name, lang, opp_id)
            assert data["status"] == "ok"
            assert data["intent"] == expected_intent, f"{wav_name}: {data}"
            assert data["turn_id"]
            assert data["assistant_turn_id"]
            assert data.get("audio_base64"), f"Expected TTS audio for {wav_name}"
            dur = _verify_wav_b64(data["audio_base64"])
            assert dur > 0.3

        hist = client.get(f"/api/v1/voice/conversation/{opp_id}").json()
        assert hist["total"] == 8
    finally:
        _close_client(client, orig)


def test_hinglish_multiturn_audio_conversation(db_session) -> None:
    """Conversation B: Hinglish customer (discovery -> matching -> objection -> negotiation)."""
    client, orig, _tenant, opp_id = _make_authenticated_client(db_session)
    try:
        turns = [
            ("hing_01.wav", "en-IN", "discovery"),
            ("hing_03.wav", "en-IN", "matching"),
            ("hing_05.wav", "en-IN", "objection"),
            ("hing_06.wav", "en-IN", "negotiation"),
        ]
        for wav_name, lang, expected_intent in turns:
            data = _send_audio_turn(client, wav_name, lang, opp_id)
            assert data["status"] == "ok"
            assert data["intent"] == expected_intent, f"{wav_name}: {data}"
            assert data.get("audio_base64")
            _verify_wav_b64(data["audio_base64"])

        hist = client.get(f"/api/v1/voice/conversation/{opp_id}").json()
        assert hist["total"] == 8
    finally:
        _close_client(client, orig)


def test_english_multiturn_audio_conversation(db_session) -> None:
    """Conversation C: English customer (discovery -> pricing -> >15% discount -> proposal)."""
    client, orig, _tenant, opp_id = _make_authenticated_client(db_session)
    try:
        turns = [
            ("en_02.wav", "en-US", "discovery"),
            ("en_13.wav", "en-US", "discovery"),
            ("en_07.wav", "en-US", "negotiation"),
            ("en_10.wav", "en-US", "proposal"),
        ]
        for wav_name, lang, expected_intent in turns:
            data = _send_audio_turn(client, wav_name, lang, opp_id)
            assert data["status"] == "ok"
            assert data["intent"] == expected_intent, f"{wav_name}: {data}"
            assert data.get("audio_base64")
            _verify_wav_b64(data["audio_base64"])

        hist = client.get(f"/api/v1/voice/conversation/{opp_id}").json()
        assert hist["total"] == 8
    finally:
        _close_client(client, orig)


def test_duplicate_cancellation_and_uncertain_commercial_guardrail(db_session) -> None:
    """Verify duplicate prevention, /voice/cancel, and uncertain commercial clarification."""
    client, orig, _tenant, opp_id = _make_authenticated_client(db_session)
    try:
        first = _send_audio_turn(client, "en_01.wav", "en-US", opp_id)
        assert first["status"] == "ok"

        dup = _send_audio_turn(client, "en_01.wav", "en-US", opp_id)
        assert dup["status"] == "duplicate_transcript"

        cancel = client.post("/api/v1/voice/cancel")
        assert cancel.status_code == 200
        assert cancel.json()["status"] == "cancelled"

        conf = assess_stt_confidence(
            "The quote is for lack of rupees for the full implementation",
            avg_logprob=-1.2,
            no_speech_prob=0.1,
        )
        assert conf["requires_clarification"] is True
        assert "ambiguous_lakh_amount" in conf["uncertain_phrases"]
    finally:
        _close_client(client, orig)
