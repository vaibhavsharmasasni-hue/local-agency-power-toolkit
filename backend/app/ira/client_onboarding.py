"""
IRA-12: Client Onboarding Automation

Service for connected client onboarding workflow.
Starts only after an appropriately authorized commercial agreement has been recorded.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum


class OnboardingState(str, Enum):
    """Onboarding workflow states."""
    DRAFT = "DRAFT"
    PENDING_CONTRACT = "PENDING_CONTRACT"
    PENDING_PAYMENT = "PENDING_PAYMENT"
    PENDING_INFORMATION = "PENDING_INFORMATION"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    READY = "READY"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class ClientOnboarding:
    """Client Onboarding Automation service."""
    
    def __init__(self):
        self._onboardings: Dict[str, Dict[str, Any]] = {}
        self._checklists: Dict[str, List[Dict[str, Any]]] = {}
    
    def create_onboarding(
        self,
        client_company_id: str,
        service_package: str,
        contract_id: Optional[str],
        payment_id: Optional[str],
        owner_id: str,
        tenant_id: str
    ) -> Dict[str, Any]:
        """
        Create a new client onboarding record.
        
        Args:
            client_company_id: ID of the client company
            service_package: Approved service package identifier
            contract_id: Signed contract ID
            payment_id: Verified payment ID
            owner_id: Owner user ID
            tenant_id: Tenant ID for isolation
            
        Returns:
            Onboarding record with initial state DRAFT
        """
        onboarding_id = str(uuid4())
        now = datetime.now(timezone.utc)
        
        onboarding = {
            "onboarding_id": onboarding_id,
            "client_company_id": client_company_id,
            "service_package": service_package,
            "contract_id": contract_id,
            "payment_id": payment_id,
            "owner_id": owner_id,
            "tenant_id": tenant_id,
            "state": OnboardingState.DRAFT,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "checklist": self._generate_default_checklist(service_package),
            "business_dna_initialized": False,
            "target_audience_configured": False,
            "icp_prepared": False,
            "campaign_objectives_set": False,
            "service_scope_defined": False,
            "delivery_milestones_set": False,
            "communication_policies_set": False,
            "operating_constraints_set": False,
            "owner_approvals": [],
            "activation_blocked_reasons": [],
        }
        
        self._onboardings[onboarding_id] = onboarding
        self._checklists[onboarding_id] = self._generate_default_checklist(service_package)
        
        return onboarding
    
    def _generate_default_checklist(self, service_package: str) -> List[Dict[str, Any]]:
        """Generate default onboarding checklist based on service package."""
        base_items = [
            {"item": "Client identity verified", "required": True, "completed": False},
            {"item": "Service package confirmed", "required": True, "completed": False},
            {"item": "Contract signed and verified", "required": True, "completed": False},
            {"item": "Payment received and verified", "required": True, "completed": False},
            {"item": "Business DNA initialized", "required": True, "completed": False},
            {"item": "Target audience configured", "required": True, "completed": False},
            {"item": "ICP prepared", "required": True, "completed": False},
            {"item": "Campaign objectives set", "required": True, "completed": False},
            {"item": "Service scope defined", "required": True, "completed": False},
            {"item": "Delivery milestones set", "required": True, "completed": False},
            {"item": "Communication policies defined", "required": True, "completed": False},
            {"item": "Operating constraints set", "required": True, "completed": False},
            {"item": "Owner approvals obtained", "required": True, "completed": False},
        ]
        
        # Add package-specific items
        if "premium" in service_package.lower():
            base_items.extend([
                {"item": "Premium features configured", "required": True, "completed": False},
                {"item": "Dedicated support assigned", "required": True, "completed": False},
            ])
        
        return base_items
    
    def update_onboarding_state(self, onboarding_id: str, new_state: OnboardingState, tenant_id: str) -> Dict[str, Any]:
        """Update onboarding state with validation."""
        onboarding = self._onboardings.get(onboarding_id)
        if not onboarding:
            raise ValueError(f"Onboarding {onboarding_id} not found")
        
        if onboarding["tenant_id"] != tenant_id:
            raise ValueError("Tenant isolation violation")
        
        # Validate state transition
        if not self._is_valid_transition(onboarding["state"], new_state):
            raise ValueError(f"Invalid state transition from {onboarding['state']} to {new_state}")
        
        # Check prerequisites for target state
        blockers = self._check_prerequisites(onboarding_id, new_state)
        if blockers and new_state not in [OnboardingState.CANCELLED, OnboardingState.PAUSED]:
            onboarding["activation_blocked_reasons"] = blockers
            raise ValueError(f"Cannot transition to {new_state}: {', '.join(blockers)}")
        
        onboarding["state"] = new_state
        onboarding["updated_at"] = datetime.now(timezone.utc).isoformat()
        onboarding["activation_blocked_reasons"] = []
        
        return onboarding
    
    def _is_valid_transition(self, current: OnboardingState, target: OnboardingState) -> bool:
        """Validate state transition."""
        valid_transitions = {
            OnboardingState.DRAFT: [OnboardingState.PENDING_CONTRACT, OnboardingState.CANCELLED],
            OnboardingState.PENDING_CONTRACT: [OnboardingState.PENDING_PAYMENT, OnboardingState.CANCELLED],
            OnboardingState.PENDING_PAYMENT: [OnboardingState.PENDING_INFORMATION, OnboardingState.CANCELLED],
            OnboardingState.PENDING_INFORMATION: [OnboardingState.PENDING_APPROVAL, OnboardingState.CANCELLED],
            OnboardingState.PENDING_APPROVAL: [OnboardingState.READY, OnboardingState.CANCELLED],
            OnboardingState.READY: [OnboardingState.ACTIVE, OnboardingState.CANCELLED],
            OnboardingState.ACTIVE: [OnboardingState.PAUSED, OnboardingState.COMPLETED, OnboardingState.CANCELLED],
            OnboardingState.PAUSED: [OnboardingState.ACTIVE, OnboardingState.CANCELLED],
            OnboardingState.COMPLETED: [OnboardingState.CANCELLED],
            OnboardingState.CANCELLED: [],
        }
        return target in valid_transitions.get(current, [])
    
    def _check_prerequisites(self, onboarding_id: str, target_state: OnboardingState) -> List[str]:
        """Check if prerequisites for target state are met."""
        onboarding = self._onboardings.get(onboarding_id)
        if not onboarding:
            return ["Onboarding not found"]
        
        checklist = self._checklists.get(onboarding_id, [])
        incomplete = [item["item"] for item in checklist if not item.get("completed", False)]
        
        blockers = []
        
        if target_state == OnboardingState.PENDING_CONTRACT:
            if not onboarding.get("contract_id"):
                blockers.append("Contract not signed")
            if not onboarding.get("contract_id"):
                blockers.append("Contract ID missing")
        
        if target_state == OnboardingState.PENDING_PAYMENT:
            if not onboarding.get("payment_id"):
                blockers.append("Payment not verified")
            if not onboarding.get("payment_id"):
                blockers.append("Payment ID missing")
        
        if target_state == OnboardingState.PENDING_INFORMATION:
            if not onboarding.get("business_dna_initialized"):
                blockers.append("Business DNA not initialized")
            if not onboarding.get("target_audience_configured"):
                blockers.append("Target audience not configured")
            if not onboarding.get("icp_prepared"):
                blockers.append("ICP not prepared")
            if not onboarding.get("campaign_objectives_set"):
                blockers.append("Campaign objectives not set")
        
        if target_state == OnboardingState.PENDING_APPROVAL:
            if not onboarding.get("service_scope_defined"):
                blockers.append("Service scope not defined")
            if not onboarding.get("delivery_milestones_set"):
                blockers.append("Delivery milestones not set")
            if not onboarding.get("communication_policies_set"):
                blockers.append("Communication policies not set")
            if not onboarding.get("operating_constraints_set"):
                blockers.append("Operating constraints not set")
        
        if target_state == OnboardingState.READY:
            if not onboarding.get("owner_approvals"):
                blockers.append("Owner approvals not obtained")
            if incomplete:
                blockers.append(f"Checklist incomplete: {', '.join(incomplete)}")
        
        if target_state == OnboardingState.ACTIVE:
            if onboarding["state"] != OnboardingState.READY:
                blockers.append("Must be in READY state before activation")
        
        return blockers
    
    def complete_checklist_item(self, onboarding_id: str, item_name: str, tenant_id: str) -> Dict[str, Any]:
        """Mark a checklist item as completed."""
        checklist = self._checklists.get(onboarding_id, [])
        for item in checklist:
            if item["item"] == item_name:
                item["completed"] = True
                item["completed_at"] = datetime.now(timezone.utc).isoformat()
                break
        return self.get_onboarding(onboarding_id)
    
    def get_onboarding(self, onboarding_id: str, tenant_id: str) -> Optional[Dict[str, Any]]:
        """Get onboarding by ID with tenant isolation."""
        onboarding = self._onboardings.get(onboarding_id)
        if not onboarding or onboarding["tenant_id"] != tenant_id:
            return None
        return onboarding
    
    def list_onboardings(self, tenant_id: str, state: Optional[OnboardingState] = None) -> List[Dict[str, Any]]:
        """List onboardings for a tenant, optionally filtered by state."""
        result = [o for o in self._onboardings.values() if o["tenant_id"] == tenant_id]
        if state:
            result = [o for o in result if o["state"] == state]
        return result
    
    def get_onboarding_progress(self, onboarding_id: str, tenant_id: str) -> Dict[str, Any]:
        """Get onboarding progress with checklist completion."""
        onboarding = self.get_onboarding(onboarding_id, tenant_id)
        if not onboarding:
            return {}
        
        checklist = self._checklists.get(onboarding_id, [])
        total = len(checklist)
        completed = sum(1 for item in checklist if item.get("completed", False))
        
        return {
            "onboarding_id": onboarding_id,
            "state": onboarding["state"],
            "checklist_total": total,
            "checklist_completed": completed,
            "completion_percentage": (completed / total * 100) if total > 0 else 0,
            "activation_blocked_reasons": onboarding.get("activation_blocked_reasons", []),
            "tenant_id": tenant_id
        }
    
    def pause_onboarding(self, onboarding_id: str, reason: str, tenant_id: str) -> Dict[str, Any]:
        """Pause an active onboarding."""
        return self.update_onboarding_state(onboarding_id, OnboardingState.PAUSED, tenant_id)
    
    def resume_onboarding(self, onboarding_id: str, tenant_id: str) -> Dict[str, Any]:
        """Resume a paused onboarding."""
        return self.update_onboarding_state(onboarding_id, OnboardingState.ACTIVE, tenant_id)
    
    def cancel_onboarding(self, onboarding_id: str, reason: str, tenant_id: str) -> Dict[str, Any]:
        """Cancel an onboarding."""
        return self.update_onboarding_state(onboarding_id, OnboardingState.CANCELLED, tenant_id)


# Module-level instance
client_onboarding = ClientOnboarding()