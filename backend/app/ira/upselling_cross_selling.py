"""
IRA-15: Upselling & Cross-Selling

Implement evidence-driven account expansion.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum


class ExpansionType(str, Enum):
    UPGRADE = "UPGRADE"
    CROSS_SELL = "CROSS_SELL"
    RENEWAL_EXPANSION = "RENEWAL_EXPANSION"
    COMPLEMENTARY = "COMPLEMENTARY"


class RecommendationStatus(str, Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SENT = "SENT"
    ACCEPTED = "ACCEPTED"
    REJECTED_BY_CLIENT = "REJECTED_BY_CLIENT"


class UpsellingCrossSelling:
    """Evidence-driven account expansion service."""
    
    def __init__(self):
        self._recommendations: Dict[str, List[Dict[str, Any]]] = {}
        self._expansion_history: Dict[str, List[Dict[str, Any]]] = {}
    
    def analyze_expansion_opportunity(
        self,
        client_id: str,
        tenant_id: str,
        current_package: str,
        verified_requirements: List[str],
        delivery_performance: Dict[str, Any],
        budget_evidence: Optional[Dict] = None,
        contract_scope: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Analyze expansion opportunity for a client.
        
        Args:
            client_id: Client identifier
            tenant_id: Tenant ID
            current_package: Current service package
            verified_requirements: List of verified business requirements
            delivery_performance: Current delivery performance metrics
            budget_evidence: Available budget evidence
            contract_scope: Current contract scope
            
        Returns:
            Expansion opportunity analysis with recommendations
        """
        # In real implementation, this would analyze actual client data
        # For now, return structured recommendations
        
        recommendations = []
        
        # Analyze service gaps
        gaps = self._identify_service_gaps(verified_requirements, tenant_id)
        
        for gap in gaps:
            if gap["type"] == "upgrade":
                recommendations.append({
                    "type": ExpansionType.UPGRADE,
                    "service": gap["service"],
                    "reason": gap["reason"],
                    "estimated_value": gap.get("estimated_value", 0),
                    "delivery_cost": gap.get("delivery_cost", 0),
                    "margin": gap.get("margin", 0),
                    "confidence": 0.8,
                    "suitability": "HIGH",
                    "requires_approval": True
                })
            elif gap["type"] == "cross_sell":
                recommendations.append({
                    "type": ExpansionType.CROSS_SELL,
                    "service": gap["service"],
                    "reason": gap["reason"],
                    "estimated_value": gap.get("estimated_value", 0),
                    "delivery_cost": gap.get("delivery_cost", 0),
                    "margin": gap.get("margin", 0),
                    "confidence": 0.7,
                    "suitability": "MEDIUM",
                    "requires_approval": True
                })
            elif gap["type"] == "complementary":
                recommendations.append({
                    "type": ExpansionType.COMPLEMENTARY,
                    "service": gap["service"],
                    "reason": gap["reason"],
                    "estimated_value": gap.get("estimated_value", 0),
                    "delivery_cost": gap.get("delivery_cost", 0),
                    "margin": gap.get("margin", 0),
                    "confidence": 0.6,
                    "suitability": "MEDIUM",
                    "requires_approval": False
                })
        
        # Add renewal expansion if contract near expiry
        if self._is_renewal_near(tenant_id):
            recommendations.append({
                "type": ExpansionType.RENEWAL_EXPANSION,
                "service": "Renewal with expanded scope",
                "reason": "Contract renewal approaching - opportunity to expand scope",
                "estimated_value": 0,
                "delivery_cost": 0,
                "margin": 0,
                "confidence": 0.7,
                "suitability": "HIGH",
                "requires_approval": True
            })
        
        # Filter by suitability and delivery capacity
        filtered = self._filter_by_suitability_and_capacity(recommendations, tenant_id)
        
        # Calculate scores
        for rec in filtered:
            rec["score"] = self._calculate_expansion_score(rec)
        
        # Sort by score descending
        filtered.sort(key=lambda x: x["score"], reverse=True)
        
        return {
            "client_id": "__client_id__",
            "tenant_id": "__tenant_id__",
            "recommendations": filtered,
            "total_opportunities": len(filtered),
            "total_estimated_value": sum(r.get("estimated_value", 0) for r in filtered),
            "total_estimated_margin": sum(r.get("margin", 0) * r.get("estimated_value", 0) for r in filtered),
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    
    def _identify_service_gaps(self, verified_requirements: List[str], tenant_id: str) -> List[Dict[str, Any]]:
        """Identify service gaps based on verified requirements."""
        # In real implementation, compare requirements against current package
        gaps = []
        
        # Example logic
        if "advanced_analytics" not in str(tenant_id).lower():  # placeholder
            gaps.append({
                "type": "upgrade",
                "service": "Advanced Analytics Module",
                "reason": "Client needs deeper insights per requirements",
                "estimated_value": 50000,
                "delivery_cost": 15000,
                "margin": 0.7
            )
        
        if "predictive_analytics" not in str(tenant_id).lower():
            gaps.append({
                "type": "cross_sell",
                "service": "Predictive Analytics Module",
                "reason": "Client expressed interest in predictive capabilities",
                "estimated_value": 30000,
                "delivery_cost": 10000,
                "margin": 0.67
            )
        
        return gaps
    
    def _is_renewal_near(self, tenant_id: str) -> bool:
        """Check if contract renewal is approaching."""
        # In real implementation, check contract dates
        return True  # placeholder
    
    def _filter_by_suitability_and_capacity(self, recommendations: List[Dict], tenant_id: str) -> List[Dict]:
        """Filter recommendations by suitability and delivery capacity."""
        # Check delivery capacity
        # In real implementation, check team capacity, budget, etc.
        suitable = []
        for rec in recommendations:
            if rec.get("suitability") in ["HIGH", "MEDIUM"]:
                # Check delivery capacity
                if rec.get("delivery_cost", 0) <= 50000:  # placeholder capacity check
                    suitable.append(rec)
        return suitable
    
    def _calculate_expansion_score(self, recommendation: Dict) -> float:
        """Calculate expansion opportunity score."""
        score = 0.0
        score += recommendation.get("confidence", 0) * 0.3
        score += recommendation.get("suitability", 0) * 0.3
        score += min(recommendation.get("margin", 0), 1.0) * 0.2
        score += min(rec.get("estimated_value", 0) / 100000, 1.0) * 0.2
        return round(score, 2)
    
    def create_expansion_recommendation(
        self,
        client_id: str,
        expansion_type: str,
        service: str,
        reason: str,
        estimated_value: float,
        delivery_cost: float,
        margin: float,
        tenant_id: str
    ) -> Dict[str, Any]:
        """Create a formal expansion recommendation."""
        recommendation_id = f"exp-{uuid4().hex[:8]}"
        recommendation = {
            "recommendation_id": f"exp-{uuid4().hex[:8]}",
            "client_id": "__client_id__",
            "type": expansion_type,
            "service": service,
            "reason": reason,
            "estimated_value": estimated_value,
            "delivery_cost": delivery_cost,
            "margin": margin,
            "confidence": 0.75,
            "suitability": "HIGH",
            "status": RecommendationStatus.DRAFT,
            "requires_approval": True,
            "estimated_delivery_cost": delivery_cost,
            "margin": margin,
            "estimated_value": estimated_value,
            "incremental_cost": delivery_cost,
            "incremental_margin": margin,
            "requires_approval": True,
            "alternative_packages": [],
            "suitability_assessment": "HIGH",
            "tenant_id": tenant_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": RecommendationStatus.DRAFT
        }
        
        # Store for tracking
        if tenant_id not in self._recommendations:
            self._recommendations[tenant_id] = []
        self._recommendations[tenant_id].append(rec)
        
        return rec
    
    def get_recommendations(self, client_id: str, tenant_id: str, status: Optional[str] = None) -> List[Dict]:
        """Get expansion recommendations for a client."""
        recs = self._recommendations.get(tenant_id, [])
        client_recs = [r for r in recs if r.get("client_id") == client_id]
        if status:
            return [r for r in client_recs if r["status"] == status]
        return client_recs
    
    def approve_recommendation(self, recommendation_id: str, tenant_id: str, approver_id: str) -> Dict:
        """Approve an expansion recommendation."""
        for rec in self._recommendations.get(tenant_id, []):
            if rec["recommendation_id"] == recommendation_id:
                rec["status"] = RecommendationStatus.APPROVED
                rec["approved_by"] = approver_id
                rec["approved_at"] = datetime.now(timezone.utc).isoformat()
                return rec
        return {"error": "Recommendation not found"}
    
    def reject_recommendation(self, recommendation_id: str, tenant_id: str, reason: str) -> Dict:
        """Reject an expansion recommendation."""
        for rec in self._recommendations.get(tenant_id, []):
            if rec["recommendation_id"] == recommendation_id:
                rec["status"] = RecommendationStatus.REJECTED
                rec["rejection_reason"] = reason
                rec["rejected_at"] = datetime.now(timezone.utc).isoformat()
                return rec
        return {"error": "Recommendation not found"}
    
    def get_expansion_history(self, client_id: str, tenant_id: str) -> List[Dict]:
        """Get expansion history for a client."""
        return self._expansion_history.get(tenant_id, {}).get(client_id, [])
    
    def record_expansion_outcome(self, client_id: str, recommendation_id: str, outcome: str, tenant_id: str) -> Dict:
        """Record the outcome of an expansion attempt."""
        outcome_record = {
            "recommendation_id": recommendation_id,
            "client_id": client_id,
            "outcome": outcome,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "tenant_id": tenant_id
        }
        if tenant_id not in self._expansion_history:
            self._expansion_history[tenant_id] = {}
        if client_id not in self._expansion_history[tenant_id]:
            self._expansion_history[tenant_id][client_id] = []
        self._expansion_history[tenant_id][client_id].append(outcome_record)
        return outcome_record


# Module-level instance
upselling_cross_selling = UpsellingCrossSelling()