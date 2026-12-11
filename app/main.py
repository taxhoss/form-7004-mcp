"""FastAPI application serving REST /v1/7004/* endpoints, PDFs, and Remote MCP at /mcp."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from mcp.server.transport_security import TransportSecuritySettings

from app.config import settings
from app.irs.validator import validate_form_7004
from app.mcp_server import mcp
from app.models import (
    CheckoutLinkRequest,
    CheckoutLinkResponse,
    FilingDraftResponse,
    FilingStatusResponse,
    Form7004ValidationRequest,
    Form7004ValidationResponse,
)
from app.pdf.form7004 import render_form_7004_preview_pdf, render_irs_acceptance_receipt_pdf
from app.store import filing_store


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="TaxHoss.com Form 7004 API & Remote MCP Server",
    version="0.2.0-sandbox",
    description=(
        "Zero-auth IRS Form 7004 validation engine, mobile checkout link generator, "
        "Form 7004 PDF preview generator, and Streamable HTTP Remote MCP server (/mcp). "
        "Pre-Launch / Pending IRS MeF Certification."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "ok": True,
        "service": "taxhoss-mcp",
        "sandbox_mode": settings.sandbox_mode,
        "storage_backend": filing_store.backend_name,
        "price_usd": settings.price_usd,
        "mcp_endpoint": "/mcp",
    }


@app.post("/v1/7004/validate", response_model=Form7004ValidationResponse)
def validate_endpoint(payload: Form7004ValidationRequest) -> Form7004ValidationResponse:
    """Statelessly validate IRS Form 7004 inputs (persists zero PII)."""
    return validate_form_7004(payload)


@app.post("/v1/7004/checkout-link", response_model=CheckoutLinkResponse)
def checkout_link_endpoint(payload: CheckoutLinkRequest) -> CheckoutLinkResponse:
    """Validate Form 7004 and create a 30-minute expiring checkout link + PDF preview URL."""
    validation = validate_form_7004(payload)
    if not validation.valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "VALIDATION_FAILED",
                "validation": validation.model_dump(mode="json"),
            },
        )

    record = filing_store.create_draft(req=payload, validation=validation)
    checkout_url = f"{settings.checkout_base_url.rstrip('/')}/7004/{record.checkout_token}"
    preview_pdf_url = f"{settings.api_base_url.rstrip('/')}/v1/7004/preview/{record.checkout_token}.pdf"
    return CheckoutLinkResponse(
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


@app.get("/v1/7004/draft/{checkout_token}", response_model=FilingDraftResponse)
def draft_endpoint(checkout_token: str) -> FilingDraftResponse:
    """Fetch draft metadata for the mobile /7004/<token> review & Apple Pay checkout page."""
    record = filing_store.get_by_token(checkout_token)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "DRAFT_NOT_FOUND"})
    return FilingDraftResponse(
        filing_id=record.filing_id,
        status=record.status,
        sandbox_mode=record.sandbox_mode,
        price_usd=record.price_usd,
        expires_at=record.expires_at,
        preview_pdf_url=f"{settings.api_base_url.rstrip('/')}/v1/7004/preview/{record.checkout_token}.pdf",
        entity_name=record.request_payload.entity_name,
        normalized_ein=record.validation.normalized_ein,
        form_code=record.request_payload.form_code,
        form_label=record.validation.form_label,
        tax_year=record.request_payload.tax_year,
        effective_name_control=record.validation.effective_name_control,
        original_due_date=record.validation.original_due_date,
        extended_due_date=record.validation.extended_due_date,
        receipt_email=record.request_payload.receipt_email,
        balance_due_usd=record.validation.balance_due_usd,
    )


@app.get("/v1/7004/preview/{checkout_token}.pdf")
def preview_pdf_endpoint(checkout_token: str) -> Response:
    """Render an inline Form 7004 draft preview PDF for taxpayer review before checkout."""
    record = filing_store.get_by_token(checkout_token)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "DRAFT_NOT_FOUND"})
    if record.status == "expired":
        raise HTTPException(status_code=410, detail={"error": "DRAFT_EXPIRED"})

    pdf_bytes = render_form_7004_preview_pdf(record)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="Form7004-Preview-{record.filing_id}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/v1/7004/receipt/{filing_id}.pdf")
def receipt_pdf_endpoint(filing_id: str) -> Response:
    """Render the IRS Form 7004 Acceptance Confirmation PDF once accepted."""
    record = filing_store.get_by_filing_id(filing_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "FILING_NOT_FOUND"})
    if record.status != "irs_accepted":
        raise HTTPException(
            status_code=409,
            detail={"error": "FILING_NOT_ACCEPTED_YET", "status": record.status},
        )

    pdf_bytes = render_irs_acceptance_receipt_pdf(record)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="Form7004-Accepted-{record.filing_id}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@app.get("/v1/7004/status/{filing_id}", response_model=FilingStatusResponse)
def status_endpoint(filing_id: str) -> FilingStatusResponse:
    """Poll current status of a TaxHoss.com Form 7004 filing."""
    record = filing_store.get_by_filing_id(filing_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "FILING_NOT_FOUND"})
    return filing_store.to_status_response(record)


@app.post("/v1/7004/sandbox/{filing_id}/accept", response_model=FilingStatusResponse)
def sandbox_accept_endpoint(filing_id: str) -> FilingStatusResponse:
    """Sandbox-only endpoint to simulate an IRS MeF acceptance acknowledgement."""
    if not settings.sandbox_mode:
        raise HTTPException(status_code=403, detail="Disabled outside sandbox mode.")
    record = filing_store.simulate_irs_acceptance(filing_id)
    if record is None:
        raise HTTPException(status_code=404, detail={"error": "FILING_NOT_FOUND"})
    return filing_store.to_status_response(record)


# Mount Streamable HTTP Remote MCP Server so POST /mcp works directly with zero 307 redirect
mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
app.mount("/", mcp_http_app)
