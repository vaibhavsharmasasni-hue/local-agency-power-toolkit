"""Models package - imports all models so Base.metadata is complete."""

from app.models.audit import (  # noqa: F401
    AuditLog,
)
from app.models.audit_event import AuditEvent  # noqa: F401
from app.models.business_profile import BusinessProfile  # noqa: F401
from app.models.call import (  # noqa: F401
    CallRecording,
)
from app.models.call_history import (  # noqa: F401
    CallDirection,
    CallOutcome,
    CallRecord,
)
from app.models.campaign import (  # noqa: F401
    CallingPreference,
    Campaign,
    CampaignMode,
    CampaignSchedule,
    CampaignStatus,
    EscalationPolicy,
    PriorityRule,
)
from app.models.client_company import ClientCompany  # noqa: F401
from app.models.client_product_service import ClientProductServiceCatalog
from app.models.coaching import (  # noqa: F401
    CallAnalysis,
    CoachingRecommendation,
    CoachingSession,
)
from app.models.consent import (  # noqa: F401
    CommunicationChannel,
    CommunicationPurpose,
    ConsentProvenance,
    ConsentRecord,
    ConsentStatus,
    DoNotContactRecord,
)
from app.models.contact import Contact  # noqa: F401
from app.models.conversation_intelligence import ConversationSession, ConversationTurn
from app.models.crm_activity import CrmActivity  # noqa: F401
from app.models.customer_discovery import CustomerDiscovery
from app.models.customer_memory import CustomerMemory
from app.models.deal import Deal  # noqa: F401
from app.models.escalation import EscalationRecord  # noqa: F401
from app.models.followup import (  # noqa: F401
    FollowUpChannel,
    FollowUpSequence,
    FollowUpSequenceStep,
    FollowUpStatus,
    FollowUpTask,
    FollowUpTaskStatus,
    FollowUpTemplate,
    FollowUpTemplateType,
)
from app.models.ideal_customer_profile import IdealCustomerProfile  # noqa: F401
from app.models.lead import Lead  # noqa: F401
from app.models.negotiation_intelligence import NegotiationPolicy, NegotiationRecord
from app.models.objection_handling import ObjectionRecord
from app.models.payment import (  # noqa: F401
    PaymentTransaction,
    PaymentWebhookEvent,
    RevenueLedgerEntry,
    RevenueLedgerSnapshot,
)
from app.models.proposal_intelligence import Proposal
from app.models.prospect_company import ProspectCompany  # noqa: F401
from app.models.research_feedback import ResearchFeedback  # noqa: F401
from app.models.research_job import ResearchJob  # noqa: F401
from app.models.research_candidate import ResearchCandidate  # noqa: F401
from app.models.research_evidence import ResearchEvidence  # noqa: F401
from app.models.research_monitoring import ResearchMonitoringSnapshot  # noqa: F401
from app.models.research_review import ResearchReview  # noqa: F401
from app.models.reviewer_account import ReviewerAccount  # noqa: F401
from app.models.sales_opportunity import SalesOpportunityContext  # noqa: F401
from app.models.sales_progression import SalesProgression
from app.models.sales_session import SalesPreparationSession  # noqa: F401
from app.models.scheduler import (  # noqa: F401
    CampaignPauseRecord,
    JobPriority,
    JobStatus,
    ScheduledCallJob,
    SchedulerState,
)
from app.models.solution_match import SolutionMatch
from app.models.user import User, UserRole  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.webhook import (  # noqa: F401
    WebhookDelivery,
    WebhookEndpoint,
)
