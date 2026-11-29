"""
Follow-up Intelligence Services Package — T-09

Draft-only follow-up template management, sequence orchestration,
and task generation for sales workflow automation.
"""

from .intelligence import (
    FollowUpIntelligenceService,
    CreateTemplateRequest,
    CreateSequenceRequest,
    AddSequenceStepRequest,
    TriggerSequenceRequest,
    TemplateResult,
    SequenceResult,
    TriggerResult,
)

__all__ = [
    "FollowUpIntelligenceService",
    "CreateTemplateRequest",
    "CreateSequenceRequest",
    "AddSequenceStepRequest",
    "TriggerSequenceRequest",
    "TemplateResult",
    "SequenceResult",
    "TriggerResult",
]