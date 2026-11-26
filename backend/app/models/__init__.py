"""Models package - imports all models so Base.metadata is complete."""

from app.models.client_company import ClientCompany  # noqa: F401
from app.models.prospect_company import ProspectCompany  # noqa: F401
from app.models.contact import Contact  # noqa: F401
from app.models.lead import Lead  # noqa: F401
from app.models.deal import Deal  # noqa: F401
from app.models.crm_activity import CrmActivity  # noqa: F401
from app.models.audit_event import AuditEvent  # noqa: F401
from app.models.reviewer_account import ReviewerAccount  # noqa: F401
from app.models.business_profile import BusinessProfile  # noqa: F401
from app.models.ideal_customer_profile import IdealCustomerProfile  # noqa: F401
from app.models.research_feedback import ResearchFeedback  # noqa: F401
from app.models.research_monitoring import ResearchMonitoringSnapshot  # noqa: F401
from app.models.sales_opportunity import SalesOpportunityContext  # noqa: F401
from app.models.client_product_service import ClientProductServiceCatalog
from app.models.customer_discovery import CustomerDiscovery
from app.models.solution_match import SolutionMatch
from app.models.conversation_intelligence import ConversationSession, ConversationTurn
from app.models.objection_handling import ObjectionRecord
from app.models.negotiation_intelligence import NegotiationPolicy, NegotiationRecord
from app.models.proposal_intelligence import Proposal
from app.models.customer_memory import CustomerMemory
from app.models.sales_progression import SalesProgression
from app.models.escalation import EscalationRecord  # noqa: F401
