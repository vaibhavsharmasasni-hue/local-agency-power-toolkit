"""
Consent Authorization Service — T-02

Centralized deny-by-default communication permission engine.
Used by every simulated communication action.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.consent import (
    ConsentRecord,
    ConsentStatus,
    CommunicationChannel,
    CommunicationPurpose,
    DoNotContactRecord,
)
from app.models.contact import Contact


@dataclass
class AuthorizationResult:
    """Result of a consent authorization check."""
    authorized: bool
    reason: str
    consent_record: Optional[ConsentRecord] = None
    dnc_record: Optional[DoNotContactRecord] = None
    requires_human_approval: bool = False


class ConsentAuthorizationService:
    """
    Centralized authorization service for communication permissions.

    Default behavior: DENY
    - UNKNOWN = DENIED
    - REVOKED = DENIED
    - EXPIRED = DENIED
    - OPTED_OUT = DENIED
    - CROSS_TENANT = DENIED

    A qualified opportunity must NEVER automatically grant communication permission.
    Internal task preparation is SEPARATE from actual external communication authorization.
    """

    def __init__(self, session: AsyncSession, tenant_id: str):
        self.session = session
        self.tenant_id = tenant_id

    async def authorize_communication(
        self,
        contact_id: str,
        purpose: CommunicationPurpose,
        channel: CommunicationChannel,
        opportunity_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
        check_time: Optional[datetime] = None,
    ) -> AuthorizationResult:
        """
        Authorize a communication action.

        Returns AuthorizationResult with authorized=True only if:
        1. Contact exists and belongs to tenant
        2. No active Do-Not-Contact blocks the channel/purpose
        3. Valid GRANTED consent record exists for contact+purpose+channel
        4. Consent not expired, not revoked, not opted out
        5. Cross-tenant access denied

        This is for EXTERNAL communication authorization only.
        Internal task preparation (drafting, scheduling) uses separate logic.
        """
        if check_time is None:
            check_time = datetime.utcnow()

        # 1. Verify contact exists and belongs to tenant
        contact = await self._get_contact(contact_id)
        if not contact:
            return AuthorizationResult(
                authorized=False,
                reason="Contact not found",
            )
        if contact.client_company_id != self.tenant_id:
            return AuthorizationResult(
                authorized=False,
                reason="CROSS_TENANT: Contact belongs to different tenant",
            )

        # 2. Check Do-Not-Contact registry (supersedes all consent)
        dnc = await self._get_active_dnc(contact_id, check_time)
        if dnc:
            if dnc.blocks_channel(channel):
                return AuthorizationResult(
                    authorized=False,
                    reason=f"DNC_BLOCKS_CHANNEL: Do-not-contact blocks {channel.value}",
                    dnc_record=dnc,
                )
            if dnc.blocks_purpose(purpose):
                return AuthorizationResult(
                    authorized=False,
                    reason=f"DNC_BLOCKS_PURPOSE: Do-not-contact blocks {purpose.value}",
                    dnc_record=dnc,
                )

        # 3. Get consent record for this contact/purpose/channel
        consent = await self._get_consent_record(contact_id, purpose, channel)
        if not consent:
            return AuthorizationResult(
                authorized=False,
                reason="UNKNOWN: No consent record found (default deny)",
            )

        # 4. Verify consent is valid (GRANTED and not expired/revoked)
        if not consent.is_valid(check_time):
            # Check specific denial reasons
            if consent.expires_at and consent.expires_at <= check_time:
                return AuthorizationResult(
                    authorized=False,
                    reason="EXPIRED: Consent has expired",
                    consent_record=consent,
                )
            if consent.status == ConsentStatus.REVOKED:
                return AuthorizationResult(
                    authorized=False,
                    reason="REVOKED: Consent has been revoked",
                    consent_record=consent,
                )
            if consent.status == ConsentStatus.OPTED_OUT:
                return AuthorizationResult(
                    authorized=False,
                    reason="OPTED_OUT: Contact has opted out",
                    consent_record=consent,
                )
            if consent.status == ConsentStatus.UNKNOWN:
                return AuthorizationResult(
                    authorized=False,
                    reason="UNKNOWN: Consent status unknown (default deny)",
                    consent_record=consent,
                )
            if consent.status == ConsentStatus.PENDING_VERIFICATION:
                return AuthorizationResult(
                    authorized=False,
                    reason="PENDING_VERIFICATION: Consent awaiting verification",
                    consent_record=consent,
                )
            # Fallback for any other invalid state
            return AuthorizationResult(
                authorized=False,
                reason="INVALID: Consent is not valid",
                consent_record=consent,
            )

        # 5. Check human approval requirement
        if consent.requires_human_approval and not consent.approved_at:
            return AuthorizationResult(
                authorized=False,
                reason="REQUIRES_HUMAN_APPROVAL: Consent requires human approval",
                consent_record=consent,
                requires_human_approval=True,
            )

        # All checks passed - authorized
        return AuthorizationResult(
            authorized=True,
            reason="AUTHORIZED: Valid consent confirmed",
            consent_record=consent,
        )

    async def authorize_preparation(
        self,
        contact_id: str,
        purpose: CommunicationPurpose,
        channel: CommunicationChannel,
    ) -> AuthorizationResult:
        """
        Authorize INTERNAL preparation only (drafting, scheduling, queueing).

        This is LESS restrictive than external communication authorization.
        It allows preparation even if consent is PENDING_VERIFICATION or requires approval,
        but still respects DNC and explicit REVOKED/OPTED_OUT.

        Actual external communication STILL requires full authorize_communication().
        """
        contact = await self._get_contact(contact_id)
        if not contact:
            return AuthorizationResult(authorized=False, reason="Contact not found")
        if contact.client_company_id != self.tenant_id:
            return AuthorizationResult(authorized=False, reason="CROSS_TENANT denied")

        # Check DNC - still blocks preparation
        dnc = await self._get_active_dnc(contact_id)
        if dnc:
            if dnc.blocks_channel(channel) or dnc.blocks_purpose(purpose):
                return AuthorizationResult(
                    authorized=False,
                    reason=f"DNC blocks preparation for {channel.value}/{purpose.value}",
                    dnc_record=dnc,
                )

        # Check for explicit opt-out/revoked - blocks preparation
        consent = await self._get_consent_record(contact_id, purpose, channel)
        if consent:
            if consent.status in (ConsentStatus.REVOKED, ConsentStatus.OPTED_OUT):
                return AuthorizationResult(
                    authorized=False,
                    reason=f"EXPLICIT_DENY: {consent.status.value}",
                    consent_record=consent,
                )

        # Allow preparation (actual send still needs full authorization)
        return AuthorizationResult(
            authorized=True,
            reason="PREPARATION_AUTHORIZED: Internal preparation allowed",
            consent_record=consent,
        )

    async def revoke_consent(
        self,
        contact_id: str,
        purpose: CommunicationPurpose,
        channel: CommunicationChannel,
        reason: str,
        revoked_by: str,
    ) -> ConsentRecord:
        """Revoke consent for a specific contact/purpose/channel."""
        consent = await self._get_consent_record(contact_id, purpose, channel)
        if not consent:
            # Create a record with REVOKED status
            consent = ConsentRecord(
                id=f"consent-{datetime.utcnow().timestamp()}",
                tenant_id=self.tenant_id,
                contact_id=contact_id,
                status=ConsentStatus.REVOKED,
                purpose=purpose,
                channel=channel,
                revoked_at=datetime.utcnow(),
                revocation_reason=reason,
                revoked_by=revoked_by,
            )
            self.session.add(consent)
        else:
            consent.status = ConsentStatus.REVOKED
            consent.revoked_at = datetime.utcnow()
            consent.revocation_reason = reason
            consent.revoked_by = revoked_by
        await self.session.flush()
        return consent

    async def opt_out_contact(self, contact_id: str, reason: str, source: str = "customer_request") -> DoNotContactRecord:
        """Add contact to global do-not-contact registry."""
        dnc = await self._get_active_dnc(contact_id)
        if not dnc:
            dnc = DoNotContactRecord(
                id=f"dnc-{datetime.utcnow().timestamp()}",
                tenant_id=self.tenant_id,
                contact_id=contact_id,
                reason=reason,
                source=source,
            )
            self.session.add(dnc)
        else:
            dnc.reason = reason
            dnc.source = source
            dnc.expires_at = None  # Make permanent
        await self.session.flush()
        return dnc

    async def grant_consent(
        self,
        contact_id: str,
        purpose: CommunicationPurpose,
        channel: CommunicationChannel,
        provenance: str = "EXPLICIT_OPT_IN",
        expires_at: Optional[datetime] = None,
        requires_human_approval: bool = False,
        verified_by: Optional[str] = None,
        verification_method: Optional[str] = None,
        verification_reference: Optional[str] = None,
    ) -> ConsentRecord:
        """Grant or update consent for a contact/purpose/channel."""
        consent = await self._get_consent_record(contact_id, purpose, channel)
        if not consent:
            consent = ConsentRecord(
                id=f"consent-{datetime.utcnow().timestamp()}",
                tenant_id=self.tenant_id,
                contact_id=contact_id,
                status=ConsentStatus.GRANTED,
                provenance=provenance,
                purpose=purpose,
                channel=channel,
                expires_at=expires_at,
                requires_human_approval=requires_human_approval,
            )
            self.session.add(consent)
        else:
            consent.status = ConsentStatus.GRANTED
            consent.provenance = provenance
            consent.expires_at = expires_at
            consent.requires_human_approval = requires_human_approval
            consent.revoked_at = None
            consent.revocation_reason = None

        if verified_by:
            consent.verified_at = datetime.utcnow()
            consent.verification_method = verification_method
            consent.verification_reference = verification_reference

        await self.session.flush()
        return consent

    # Private helper methods

    async def _get_contact(self, contact_id: str) -> Optional[Contact]:
        result = await self.session.execute(
            select(Contact).where(Contact.id == contact_id)
        )
        return result.scalar_one_or_none()

    async def _get_consent_record(
        self,
        contact_id: str,
        purpose: CommunicationPurpose,
        channel: CommunicationChannel,
    ) -> Optional[ConsentRecord]:
        result = await self.session.execute(
            select(ConsentRecord).where(
                ConsentRecord.tenant_id == self.tenant_id,
                ConsentRecord.contact_id == contact_id,
                ConsentRecord.purpose == purpose,
                ConsentRecord.channel == channel,
            )
        )
        return result.scalar_one_or_none()

    async def _get_active_dnc(
        self,
        contact_id: str,
        check_time: Optional[datetime] = None,
    ) -> Optional[DoNotContactRecord]:
        if check_time is None:
            check_time = datetime.utcnow()

        result = await self.session.execute(
            select(DoNotContactRecord).where(
                DoNotContactRecord.tenant_id == self.tenant_id,
                DoNotContactRecord.contact_id == contact_id,
            )
        )
        dnc = result.scalar_one_or_none()
        if dnc and dnc.is_active(check_time):
            return dnc
        return None