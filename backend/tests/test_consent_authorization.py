"""
Tests for T-02: Consent and Communication Permissions
"""

import pytest
from datetime import datetime, timedelta

from app.models.consent import (
    ConsentRecord,
    DoNotContactRecord,
    ConsentStatus,
    ConsentProvenance,
    CommunicationChannel,
    CommunicationPurpose,
)
from app.models.contact import Contact
from app.services.consent.authorization import ConsentAuthorizationService, AuthorizationResult
from unittest.mock import AsyncMock


class TestConsentRecord:
    """Tests for ConsentRecord model."""

    def test_is_valid_granted_not_expired(self):
        """GRANTED consent not expired should be valid."""
        consent = ConsentRecord(
            id="test-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert consent.is_valid() is True

    def test_is_valid_expired(self):
        """EXPIRED consent should not be valid."""
        consent = ConsentRecord(
            id="test-2",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            expires_at=datetime.utcnow() - timedelta(days=1),
        )
        assert consent.is_valid() is False

    def test_is_valid_revoked(self):
        """REVOKED consent should not be valid."""
        consent = ConsentRecord(
            id="test-3",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.REVOKED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert consent.is_valid() is False

    def test_is_denied_states(self):
        """Denied states should return True for is_denied."""
        for status in [ConsentStatus.UNKNOWN, ConsentStatus.REVOKED, ConsentStatus.EXPIRED, ConsentStatus.OPTED_OUT]:
            consent = ConsentRecord(
                id=f"test-{status.value}",
                tenant_id="tenant-1",
                contact_id="contact-1",
                status=status,
                purpose=CommunicationPurpose.SALES_OUTREACH,
                channel=CommunicationChannel.VOICE,
            )
            assert consent.is_denied() is True

    def test_granted_not_denied(self):
        """GRANTED should not be denied."""
        consent = ConsentRecord(
            id="test-granted",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert consent.is_denied() is False


class TestDoNotContactRecord:
    """Tests for DoNotContactRecord model."""

    def test_is_active_no_expiry(self):
        """DNC with no expiry should be active."""
        dnc = DoNotContactRecord(
            id="dnc-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
        )
        assert dnc.is_active() is True

    def test_is_active_expired(self):
        """Expired DNC should not be active."""
        dnc = DoNotContactRecord(
            id="dnc-2",
            tenant_id="tenant-1",
            contact_id="contact-1",
            expires_at=datetime.utcnow() - timedelta(days=1),
        )
        assert dnc.is_active() is False

    def test_blocks_all_channels_by_default(self):
        """DNC should block all channels by default."""
        dnc = DoNotContactRecord(
            id="dnc-3",
            tenant_id="tenant-1",
            contact_id="contact-1",
            applies_to_all_channels=True,
        )
        for channel in CommunicationChannel:
            assert dnc.blocks_channel(channel) is True

    def test_blocks_specific_channels(self):
        """DNC should block only specified channels when not all."""
        import json
        dnc = DoNotContactRecord(
            id="dnc-4",
            tenant_id="tenant-1",
            contact_id="contact-1",
            applies_to_all_channels=False,
            channels=json.dumps([CommunicationChannel.VOICE.value, CommunicationChannel.SMS.value]),
        )
        assert dnc.blocks_channel(CommunicationChannel.VOICE) is True
        assert dnc.blocks_channel(CommunicationChannel.SMS) is True
        assert dnc.blocks_channel(CommunicationChannel.EMAIL) is False


class TestConsentAuthorizationService:
    """Tests for ConsentAuthorizationService."""

    @pytest.fixture
    def mock_session(self):
        """Mock session for testing."""
        from unittest.mock import AsyncMock, MagicMock
        return AsyncMock()

    @pytest.fixture
    def auth_service(self, mock_session):
        return ConsentAuthorizationService(mock_session, "tenant-1")

    @pytest.mark.asyncio
    async def test_authorize_unknown_contact(self, auth_service):
        """Unknown contact should be denied."""
        # Mock contact not found
        auth_service._get_contact = AsyncMock(return_value=None)

        result = await auth_service.authorize_communication(
            contact_id="unknown-contact",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "not found" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_authorize_cross_tenant_denied(self, auth_service):
        """Cross-tenant contact should be denied."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="other-tenant")
        auth_service._get_contact = AsyncMock(return_value=contact)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "CROSS_TENANT" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_dnc_blocks(self, auth_service):
        """Active DNC should block authorization."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        dnc = DoNotContactRecord(
            id="dnc-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            applies_to_all_channels=True,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=dnc)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "DNC" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_no_consent_record(self, auth_service):
        """Missing consent record should be denied (default deny)."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=None)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "UNKNOWN" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_granted_consent(self, auth_service):
        """Valid GRANTED consent should authorize."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is True
        assert result.consent_record == consent

    @pytest.mark.asyncio
    async def test_authorize_expired_consent(self, auth_service):
        """Expired consent should be denied."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            expires_at=datetime.utcnow() - timedelta(days=1),
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "EXPIRED" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_revoked_consent(self, auth_service):
        """Revoked consent should be denied."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.REVOKED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "REVOKED" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_opted_out(self, auth_service):
        """Opted out consent should be denied."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.OPTED_OUT,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "OPTED_OUT" in result.reason

    @pytest.mark.asyncio
    async def test_authorize_requires_human_approval(self, auth_service):
        """Consent requiring human approval should be denied without approval."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.GRANTED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
            requires_human_approval=True,
            approved_at=None,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        assert result.authorized is False
        assert "REQUIRES_HUMAN_APPROVAL" in result.reason
        assert result.requires_human_approval is True

    @pytest.mark.asyncio
    async def test_authorize_preparation_less_restrictive(self, auth_service):
        """Preparation authorization should allow pending verification."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.PENDING_VERIFICATION,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        # Full authorization should deny
        full_result = await auth_service.authorize_communication(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert full_result.authorized is False

        # Preparation should allow
        prep_result = await auth_service.authorize_preparation(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert prep_result.authorized is True
        assert "PREPARATION" in prep_result.reason

    @pytest.mark.asyncio
    async def test_authorize_preparation_blocks_revoked(self, auth_service):
        """Preparation should still block explicitly revoked/opted_out."""
        from unittest.mock import AsyncMock
        from app.models.contact import Contact

        contact = Contact(id="contact-1", client_company_id="tenant-1")
        consent = ConsentRecord(
            id="consent-1",
            tenant_id="tenant-1",
            contact_id="contact-1",
            status=ConsentStatus.REVOKED,
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )

        auth_service._get_contact = AsyncMock(return_value=contact)
        auth_service._get_active_dnc = AsyncMock(return_value=None)
        auth_service._get_consent_record = AsyncMock(return_value=consent)

        prep_result = await auth_service.authorize_preparation(
            contact_id="contact-1",
            purpose=CommunicationPurpose.SALES_OUTREACH,
            channel=CommunicationChannel.VOICE,
        )
        assert prep_result.authorized is False
        assert "EXPLICIT_DENY" in prep_result.reason


if __name__ == "__main__":
    pytest.main([__file__, "-v"])