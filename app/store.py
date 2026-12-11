"""Ephemeral filing draft & status stores (Supabase Postgres + In-Memory fallback)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import secrets
from typing import Any, Protocol
from urllib.parse import quote

import httpx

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
    price_usd: int = 9
    irs_submission_id: str | None = None
    accepted_at: datetime | None = None
    confirmation_pdf_url: str | None = None
    irs_rejection_errors: list[IrsRejectionError] = field(default_factory=list)


class FilingStore(Protocol):
    @property
    def backend_name(self) -> str: ...

    def create_draft(
        self,
        req: CheckoutLinkRequest,
        validation: Form7004ValidationResponse,
        ttl_minutes: int | None = None,
    ) -> FilingRecord: ...

    def get_by_filing_id(self, filing_id: str) -> FilingRecord | None: ...

    def get_by_token(self, checkout_token: str) -> FilingRecord | None: ...

    def simulate_irs_acceptance(self, filing_id: str) -> FilingRecord | None: ...

    def to_status_response(self, record: FilingRecord) -> FilingStatusResponse: ...

    def clear(self) -> None: ...


def _generate_synthetic_submission_id(now: datetime) -> str:
    """IRS MeF Submission IDs are 20 digits: EFIN(6) + YYYYDDD(7) + unique(7)."""
    julian_day = now.timetuple().tm_yday
    return f"000000{now.year}{julian_day:03d}{secrets.randbelow(10_000_000):07d}"


def _receipt_url(filing_id: str) -> str:
    return f"{settings.api_base_url.rstrip('/')}/v1/7004/receipt/{filing_id}.pdf"


def _to_status_response(record: FilingRecord) -> FilingStatusResponse:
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


class InMemoryFilingStore:
    """Fast single-process store used for unit tests and zero-config local runs."""

    @property
    def backend_name(self) -> str:
        return "memory"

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
            price_usd=settings.price_usd,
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
        record = self.get_by_filing_id(filing_id)
        if record is None:
            return None
        now = datetime.now(timezone.utc)
        record.status = "irs_accepted"
        record.irs_submission_id = _generate_synthetic_submission_id(now)
        record.accepted_at = now
        record.updated_at = now
        record.confirmation_pdf_url = _receipt_url(record.filing_id)
        return record

    def to_status_response(self, record: FilingRecord) -> FilingStatusResponse:
        return _to_status_response(record)

    def clear(self) -> None:
        self._by_filing_id.clear()
        self._by_token.clear()

    @staticmethod
    def _apply_lazy_expiration(record: FilingRecord) -> None:
        if record.status == "pending_payment" and datetime.now(timezone.utc) >= record.expires_at:
            record.status = "expired"
            record.updated_at = datetime.now(timezone.utc)


class SupabaseFilingStore:
    """
    Persistent Postgres store using Supabase PostgREST (/rest/v1/filings).
    Supports both new `sb_secret_...` keys and legacy `service_role` JWT keys.
    """

    @property
    def backend_name(self) -> str:
        return "supabase"

    def __init__(self, supabase_url: str, service_role_key: str, timeout: float = 10.0) -> None:
        self._base_url = f"{supabase_url.rstrip('/')}/rest/v1/filings"
        self._headers: dict[str, str] = {
            "Content-Type": "application/json",
            "apikey": service_role_key,
        }
        if service_role_key.startswith("eyJ"):
            self._headers["Authorization"] = f"Bearer {service_role_key}"
        self._timeout = timeout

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

        row = {
            "filing_id": filing_id,
            "checkout_token": checkout_token,
            "status": "pending_payment",
            "sandbox_mode": settings.sandbox_mode,
            "price_usd": settings.price_usd,
            "receipt_email": str(req.receipt_email),
            "form_code": req.form_code.strip(),
            "tax_year": req.tax_year,
            "derived_name_control": validation.derived_name_control,
            "effective_name_control": validation.effective_name_control,
            "original_due_date": (
                validation.original_due_date.isoformat() if validation.original_due_date else None
            ),
            "extended_due_date": (
                validation.extended_due_date.isoformat() if validation.extended_due_date else None
            ),
            "request_payload": req.model_dump(mode="json"),
            "validation_result": validation.model_dump(mode="json"),
            "expires_at": expires_at.isoformat(),
        }

        headers = {**self._headers, "Prefer": "return=representation"}
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(self._base_url, headers=headers, json=row)
            resp.raise_for_status()
            rows = resp.json()
        return self._row_to_record(rows[0])

    def get_by_filing_id(self, filing_id: str) -> FilingRecord | None:
        return self._fetch_single("filing_id", filing_id)

    def get_by_token(self, checkout_token: str) -> FilingRecord | None:
        return self._fetch_single("checkout_token", checkout_token)

    def simulate_irs_acceptance(self, filing_id: str) -> FilingRecord | None:
        existing = self.get_by_filing_id(filing_id)
        if existing is None:
            return None
        now = datetime.now(timezone.utc)
        patch = {
            "status": "irs_accepted",
            "irs_submission_id": _generate_synthetic_submission_id(now),
            "accepted_at": now.isoformat(),
            "confirmation_pdf_url": _receipt_url(filing_id),
        }
        return self._patch_by_filing_id(filing_id, patch)

    def to_status_response(self, record: FilingRecord) -> FilingStatusResponse:
        return _to_status_response(record)

    def clear(self) -> None:
        # No-op safety guard: never wipe Postgres rows from clear().
        pass

    def _fetch_single(self, column: str, value: str) -> FilingRecord | None:
        url = f"{self._base_url}?{column}=eq.{quote(value, safe='')}&limit=1"
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.get(url, headers=self._headers)
            resp.raise_for_status()
            rows = resp.json()
        if not rows:
            return None
        record = self._row_to_record(rows[0])
        if record.status == "pending_payment" and datetime.now(timezone.utc) >= record.expires_at:
            updated = self._patch_by_filing_id(record.filing_id, {"status": "expired"})
            return updated or record
        return record

    def _patch_by_filing_id(self, filing_id: str, patch: dict[str, Any]) -> FilingRecord | None:
        url = f"{self._base_url}?filing_id=eq.{quote(filing_id, safe='')}"
        headers = {**self._headers, "Prefer": "return=representation"}
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.patch(url, headers=headers, json=patch)
            resp.raise_for_status()
            rows = resp.json()
        if not rows:
            return None
        return self._row_to_record(rows[0])

    @staticmethod
    def _parse_dt(raw: str | None) -> datetime | None:
        if not raw:
            return None
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))

    @classmethod
    def _row_to_record(cls, row: dict[str, Any]) -> FilingRecord:
        errors = [IrsRejectionError(**e) for e in (row.get("irs_rejection_errors") or [])]
        return FilingRecord(
            filing_id=row["filing_id"],
            checkout_token=row["checkout_token"],
            status=row["status"],
            sandbox_mode=bool(row.get("sandbox_mode", True)),
            price_usd=int(row.get("price_usd", 9)),
            created_at=cls._parse_dt(row["created_at"]) or datetime.now(timezone.utc),
            expires_at=cls._parse_dt(row["expires_at"]) or datetime.now(timezone.utc),
            updated_at=cls._parse_dt(row["updated_at"]) or datetime.now(timezone.utc),
            request_payload=CheckoutLinkRequest.model_validate(row["request_payload"]),
            validation=Form7004ValidationResponse.model_validate(row["validation_result"]),
            irs_submission_id=row.get("irs_submission_id"),
            accepted_at=cls._parse_dt(row.get("accepted_at")),
            confirmation_pdf_url=row.get("confirmation_pdf_url"),
            irs_rejection_errors=errors,
        )


def build_filing_store() -> FilingStore:
    if settings.supabase_url and settings.supabase_service_role_key:
        return SupabaseFilingStore(
            supabase_url=settings.supabase_url,
            service_role_key=settings.supabase_service_role_key,
        )
    return InMemoryFilingStore()


filing_store: FilingStore = build_filing_store()
