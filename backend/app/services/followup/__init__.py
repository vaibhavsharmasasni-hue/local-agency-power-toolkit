"""
Follow-up Intelligence Services Package — T-09

Draft-only follow-up template management, sequence orchestration,
and task generation for sales workflow automation.
"""

from .intelligence import (
    AddSequenceStepRequest,
    CreateSequenceRequest,
    CreateTemplateRequest,
    FollowUpIntelligenceService,
    SequenceResult,
    TemplateResult,
    TriggerResult,
    TriggerSequenceRequest,
)

__all__ = [
    "AddSequenceStepRequest",
    "CreateSequenceRequest",
    "CreateTemplateRequest",
    "FollowUpIntelligenceService",
    "SequenceResult",
    "TemplateResult",
    "TriggerResult",
    "TriggerSequenceRequest",
]