from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


FormCode = Literal["09", "25", "12"]

FilingStatus = Literal[
    "pending_payment",
    "expired",
    "paid_queued",
    "transmitted_to_irs",
    "irs_accepted",
    "irs_rejected",
]


class UsAddress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    street: str = Field(..., description="Primary street address (IRS MeF max 35 chars).")
    street2: str | None = Field(default=None, description="Optional suite/unit number (IRS MeF max 35 chars).")
    city: str = Field(..., description="US city name (IRS MeF max 22 chars).")
    state: str = Field(..., description="2-letter US state or territory abbreviation (e.g. TX, DE, CA).")
    zip: str = Field(..., description="5-digit or ZIP+4 US postal code.")


class Form7004ValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_name: str = Field(..., description="Legal business name as registered with the IRS (Form SS-4 / CP-575).")
    ein: str = Field(..., description="9-digit Employer Identification Number (XX-XXXXXXX or XXXXXXXXX).")
    name_control: str | None = Field(
        default=None,
        description="Optional 4-character IRS Business Name Control override. If omitted, derived automatically.",
    )
    form_code: str = Field(
        ...,
        description="IRS Form 7004 Part I code: '09' = Form 1065, '25' = Form 1120-S, '12' = Form 1120.",
    )
    tax_year: int = Field(..., description="4-digit calendar tax year (e.g., 2026).")
    is_fiscal_year: bool = Field(default=False, description="Set true only for non-calendar fiscal year filers.")
    tax_year_start: date | None = Field(default=None, description="Required if is_fiscal_year is true (YYYY-MM-DD).")
    tax_year_end: date | None = Field(default=None, description="Required if is_fiscal_year is true (YYYY-MM-DD).")
    address: UsAddress
    tentative_tax_usd: float = Field(default=0.0, ge=0.0, description="Form 7004 Line 6 tentative total tax in USD.")
    payments_and_credits_usd: float = Field(
        default=0.0, ge=0.0, description="Form 7004 Line 7 total payments and refundable credits in USD."
    )


class ValidationIssue(BaseModel):
    field: str
    code: str
    message: str


class Form7004ValidationResponse(BaseModel):
    valid: bool
    normalized_ein: str | None = None
    derived_name_control: str
    effective_name_control: str
    form_label: str | None = None
    original_due_date: date | None = None
    extended_due_date: date | None = None
    balance_due_usd: float
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CheckoutLinkRequest(Form7004ValidationRequest):
    receipt_email: EmailStr = Field(
        ..., description="Email address where the official IRS Accepted PDF confirmation will be sent."
    )


class CheckoutLinkResponse(BaseModel):
    filing_id: str
    checkout_url: str
    preview_pdf_url: str
    expires_at: datetime
    price_usd: int
    status: Literal["pending_payment", "waitlist_preview"]
    sandbox_mode: bool
    validation: Form7004ValidationResponse
    notice: str | None = None


class FilingDraftResponse(BaseModel):
    filing_id: str
    status: FilingStatus
    sandbox_mode: bool
    price_usd: int
    expires_at: datetime
    preview_pdf_url: str
    entity_name: str
    normalized_ein: str | None = None
    form_code: str
    form_label: str | None = None
    tax_year: int
    effective_name_control: str
    original_due_date: date | None = None
    extended_due_date: date | None = None
    receipt_email: EmailStr
    balance_due_usd: float


class IrsRejectionError(BaseModel):
    rule_number: str
    message: str


class FilingStatusResponse(BaseModel):
    filing_id: str
    status: FilingStatus
    sandbox_mode: bool
    irs_submission_id: str | None = None
    accepted_at: datetime | None = None
    extended_due_date: date | None = None
    confirmation_pdf_url: str | None = None
    irs_rejection_errors: list[IrsRejectionError] = Field(default_factory=list)
    updated_at: datetime
