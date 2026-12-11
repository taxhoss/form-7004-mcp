"""TaxHoss.com Public Zero-Auth Remote MCP Server (Streamable HTTP)."""

from datetime import date
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.config import settings
from app.irs.validator import validate_form_7004
from app.models import (
    CheckoutLinkRequest,
    CheckoutLinkResponse,
    Form7004ValidationRequest,
    UsAddress,
)
from app.store import filing_store

mcp = MCPServer(
    name="taxhoss-form-7004",
    title="TaxHoss.com IRS Form 7004 e-File MCP Server",
    version="0.1.0-sandbox",
    website_url="https://taxhoss.com",
    description=(
        "Zero-auth Remote MCP server for IRS Form 7004 business tax extensions "
        "(Form 1065 Code 09, Form 1120-S Code 25, Form 1120 Code 12)."
    ),
    instructions=(
        "TaxHoss.com public zero-auth Remote MCP server for IRS Form 7004 business tax extensions "
        "(Form 1065 Code 09, Form 1120-S Code 25, Form 1120 Code 12). "
        "Always call validate_7004 first to confirm the user's EIN, IRS Name Control, address, "
        "Form Code, and $0 balance-due eligibility before calling create_checkout_link."
    ),
)


def _parse_optional_date(raw: str | None) -> date | None:
    if not raw:
        return None
    return date.fromisoformat(raw)


@mcp.tool(
    name="validate_7004",
    description=(
        "Stateless real-time validator for IRS Form 7004 (Automatic Extension of Time to File Business "
        "Income Tax Returns). Validates EIN format and IRS 2-digit prefix, derives the 4-character IRS "
        "Business Name Control, checks US mailing address/MeF length limits, verifies IRS Form Code "
        "(09 = Form 1065, 25 = Form 1120-S, 12 = Form 1120), calculates statutory & extended due dates, "
        "and enforces V1 $0 balance-due rules. Persists ZERO PII."
    ),
    annotations=ToolAnnotations(
        title="Validate IRS Form 7004 Inputs",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def validate_7004_tool(
    entity_name: str,
    ein: str,
    form_code: str,
    tax_year: int,
    street: str,
    city: str,
    state: str,
    zip_code: str,
    street2: str | None = None,
    name_control: str | None = None,
    is_fiscal_year: bool = False,
    tax_year_start: str | None = None,
    tax_year_end: str | None = None,
    tentative_tax_usd: float = 0.0,
    payments_and_credits_usd: float = 0.0,
) -> dict[str, Any]:
    """Validate IRS Form 7004 fields without storing any PII."""
    try:
        req = Form7004ValidationRequest(
            entity_name=entity_name,
            ein=ein,
            name_control=name_control,
            form_code=form_code,
            tax_year=tax_year,
            is_fiscal_year=is_fiscal_year,
            tax_year_start=_parse_optional_date(tax_year_start),
            tax_year_end=_parse_optional_date(tax_year_end),
            address=UsAddress(
                street=street,
                street2=street2,
                city=city,
                state=state,
                zip=zip_code,
            ),
            tentative_tax_usd=tentative_tax_usd,
            payments_and_credits_usd=payments_and_credits_usd,
        )
    except ValueError as exc:
        return {
            "valid": False,
            "errors": [{"field": "input", "code": "INVALID_INPUT", "message": str(exc)}],
            "warnings": [],
        }

    result = validate_form_7004(req)
    return result.model_dump(mode="json")


@mcp.tool(
    name="create_checkout_link",
    description=(
        "Validates Form 7004 inputs and creates a short-lived (30-minute TTL) mobile review and "
        "Apple Pay / Stripe checkout URL (https://taxhoss.com/7004/<token>) for $9 flat. "
        "Does NOT charge the user or transmit to the IRS until the user opens the link, reviews "
        "the filled Form 7004 PDF preview, accepts IRC §7216 consent & Terms of Service, and pays."
    ),
    annotations=ToolAnnotations(
        title="Create One-Time Form 7004 Checkout Link",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
def create_checkout_link_tool(
    entity_name: str,
    ein: str,
    form_code: str,
    tax_year: int,
    street: str,
    city: str,
    state: str,
    zip_code: str,
    receipt_email: str,
    street2: str | None = None,
    name_control: str | None = None,
    is_fiscal_year: bool = False,
    tax_year_start: str | None = None,
    tax_year_end: str | None = None,
    tentative_tax_usd: float = 0.0,
    payments_and_credits_usd: float = 0.0,
) -> dict[str, Any]:
    """Create a 30-minute ephemeral checkout URL for a validated Form 7004."""
    try:
        req = CheckoutLinkRequest(
            entity_name=entity_name,
            ein=ein,
            name_control=name_control,
            form_code=form_code,
            tax_year=tax_year,
            is_fiscal_year=is_fiscal_year,
            tax_year_start=_parse_optional_date(tax_year_start),
            tax_year_end=_parse_optional_date(tax_year_end),
            address=UsAddress(
                street=street,
                street2=street2,
                city=city,
                state=state,
                zip=zip_code,
            ),
            tentative_tax_usd=tentative_tax_usd,
            payments_and_credits_usd=payments_and_credits_usd,
            receipt_email=receipt_email,
        )
    except Exception as exc:
        return {
            "ok": False,
            "error": "INVALID_INPUT",
            "message": str(exc),
        }

    validation = validate_form_7004(req)
    if not validation.valid:
        return {
            "ok": False,
            "error": "VALIDATION_FAILED",
            "message": "Fix the validation errors before creating a checkout link.",
            "validation": validation.model_dump(mode="json"),
        }

    record = filing_store.create_draft(req=req, validation=validation)
    checkout_url = f"{settings.checkout_base_url.rstrip('/')}/7004/{record.checkout_token}"
    preview_pdf_url = f"{settings.api_base_url.rstrip('/')}/v1/7004/preview/{record.checkout_token}.pdf"

    resp = CheckoutLinkResponse(
        filing_id=record.filing_id,
        checkout_url=checkout_url,
        preview_pdf_url=preview_pdf_url,
        expires_at=record.expires_at,
        price_usd=settings.price_usd,
        status="waitlist_preview" if settings.sandbox_mode else "pending_payment",
        sandbox_mode=settings.sandbox_mode,
        validation=validation,
        notice=(
            "SANDBOX PREVIEW MODE — TaxHoss.com is pending IRS MeF certification. "
            "No real payment is charged and no filing is transmitted to the IRS."
            if settings.sandbox_mode
            else None
        ),
    )
    return resp.model_dump(mode="json")


@mcp.tool(
    name="check_status",
    description=(
        "Checks the current status of a TaxHoss.com Form 7004 filing by filing_id, including "
        "IRS MeF Submission ID, acceptance/rejection status, IRS rejection error codes (if any), "
        "and the official IRS Accepted PDF confirmation URL once acknowledged."
    ),
    annotations=ToolAnnotations(
        title="Check IRS Form 7004 Filing Status",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
def check_status_tool(filing_id: str) -> dict[str, Any]:
    """Poll status of an existing Form 7004 filing."""
    record = filing_store.get_by_filing_id(filing_id.strip())
    if record is None:
        return {
            "found": False,
            "filing_id": filing_id,
            "error": "FILING_NOT_FOUND",
            "message": "No filing found with that filing_id.",
        }
    return filing_store.to_status_response(record).model_dump(mode="json")
