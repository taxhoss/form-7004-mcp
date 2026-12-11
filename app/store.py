"""Ephemeral filing draft & status store (in-memory for local/sandbox testing)."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import secrets

from app.config import settings
from app.models import (
    CheckoutLinkRequest,
    FilingStatus,
    FilingStatusResponse,
    Form7004ValidationResponse,
    IrsRejectionError,
)


@dataclass
class FilingRecord:
    filing_id: str
    checkout_token: str
    status: FilingStatus
    sandbox_mode: bool
    created_at: datetime
    expires_at: datetime
    updated_at: datetime
    request_payload: CheckoutLinkRequest
    validation: Form7004ValidationResponse
    irs_submission_id: str | None = None
    accepted_at: datetime | None = None
    confirmation_pdf_url: str | None = None
    irs_rejection_errors: list[IrsRejectionError] = field(default_factory=list)


class InMemoryFilingStore:
    """
    Thread-safe-enough single-process store for local development, pytest,
    and sandbox preview testing. Replaced by encrypted Postgres in production.
    """

    def __init__(self) -> None:
        self._by_filing_id: dict[str, FilingRecord] = {}
        self._by_token: dict[str, str] = {}

    def create_draft(
        self,
        req: CheckoutLinkRequest,
        validation: Form7004ValidationResponse,
        ttl_minutes: int | None = None,
    ) -> FilingRecord:
        now = datetime.now(timezone.utc)
        ttl = ttl_minutes if ttl_minutes is not None else settings.checkout_ttl_minutes
        expires_at = now + timedelta(minutes=ttl)

        filing_id = f"fil_{secrets.token_urlsafe(12)}"
        checkout_token = f"tk_{secrets.token_urlsafe(18)}"

        record = FilingRecord(
            filing_id=filing_id,
            checkout_token=checkout_token,
            status="pending_payment",
            sandbox_mode=settings.sandbox_mode,
            created_at=now,
            expires_at=expires_at,
            updated_at=now,
            request_payload=req,
            validation=validation,
        )
        self._by_filing_id[filing_id] = record
        self._by_token[checkout_token] = filing_id
        return record

    def get_by_filing_id(self, filing_id: str) -> FilingRecord | None:
        record = self._by_filing_id.get(filing_id)
        if record is None:
            return None
        self._apply_lazy_expiration(record)
        return record

    def get_by_token(self, checkout_token: str) -> FilingRecord | None:
        filing_id = self._by_token.get(checkout_token)
        if not filing_id:
            return None
        return self.get_by_filing_id(filing_id)

    def simulate_irs_acceptance(self, filing_id: str) -> FilingRecord | None:
        """Sandbox-only helper to test the full pending_payment -> irs_accepted lifecycle."""
        record = self.get_by_filing_id(filing_id)
        if record is None:
            return None
        now = datetime.now(timezone.utc)
        # IRS MeF Submission IDs are 20 digits: EFIN(6) + YYYYDDD(7) + unique(7)
        julian_day = now.timetuple().tm_yday
        synthetic_sub_id = f"000000{now.year}{julian_day:03d}{secrets.randbelow(10_000_000):07d}"
        record.status = "irs_accepted"
        record.irs_submission_id = synthetic_sub_id
        record.accepted_at = now
        record.updated_at = now
        record.confirmation_pdf_url = (
            f"{settings.checkout_base_url.rstrip('/')}/api/sandbox/receipt/{record.filing_id}.pdf"
        )
        return record

    def to_status_response(self, record: FilingRecord) -> FilingStatusResponse:
        extended_due: date | None = record.validation.extended_due_date
        return FilingStatusResponse(
            filing_id=record.filing_id,
            status=record.status,
            sandbox_mode=record.sandbox_mode,
            irs_submission_id=record.irs_submission_id,
            accepted_at=record.accepted_at,
            extended_due_date=extended_due,
            confirmation_pdf_url=record.confirmation_pdf_url,
            irs_rejection_errors=record.irs_rejection_errors,
            updated_at=record.updated_at,
        )

    def clear(self) -> None:
        self._by_filing_id.clear()
        self._by_token.clear()

    @staticmethod
    def _apply_lazy_expiration(record: FilingRecord) -> None:
        if record.status == "pending_payment" and datetime.now(timezone.utc) >= record.expires_at:
            record.status = "expired"
            record.updated_at = datetime.now(timezone.utc)


filing_store = InMemoryFilingStore()
