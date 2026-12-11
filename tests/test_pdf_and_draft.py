from datetime import timedelta
from io import BytesIO

import httpx
import pytest
from pypdf import PdfReader

from app.main import app
from app.store import InMemoryFilingStore, SupabaseFilingStore, filing_store


@pytest.fixture(autouse=True)
def reset_store() -> None:
    filing_store.clear()


@pytest.mark.asyncio
async def test_draft_preview_pdf_and_acceptance_receipt_pdf() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        checkout_res = await client.post(
            "/v1/7004/checkout-link",
            json={
                "entity_name": "Acme Ventures LLC",
                "ein": "84-1234567",
                "form_code": "09",
                "tax_year": 2026,
                "address": {
                    "street": "100 Main St",
                    "street2": "Suite 400",
                    "city": "Austin",
                    "state": "TX",
                    "zip": "78701",
                },
                "receipt_email": "founder@acme.com",
            },
        )
        assert checkout_res.status_code == 200
        body = checkout_res.json()
        filing_id = body["filing_id"]
        token = body["checkout_url"].rsplit("/", 1)[-1]
        assert body["preview_pdf_url"].endswith(f"/v1/7004/preview/{token}.pdf")

        # 1. Draft metadata endpoint for mobile /7004/<token> page
        draft_res = await client.get(f"/v1/7004/draft/{token}")
        assert draft_res.status_code == 200
        draft = draft_res.json()
        assert draft["filing_id"] == filing_id
        assert draft["effective_name_control"] == "ACME"
        assert draft["price_usd"] == 9

        # 2. Preview PDF returns valid flattened official IRS Form 7004 bytes
        pdf_res = await client.get(f"/v1/7004/preview/{token}.pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-1.")
        preview_reader = PdfReader(BytesIO(pdf_res.content))
        assert len(preview_reader.pages) == 1
        preview_text = preview_reader.pages[0].extract_text() or ""
        assert "7004" in preview_text
        assert "Acme Ventures LLC" in preview_text
        assert "84-1234567" in preview_text

        # 3. Receipt PDF is 409 before acceptance
        early_receipt = await client.get(f"/v1/7004/receipt/{filing_id}.pdf")
        assert early_receipt.status_code == 409

        # 4. After sandbox acceptance, Receipt PDF is 2 pages (Cover + Official Form 7004)
        accept_res = await client.post(f"/v1/7004/sandbox/{filing_id}/accept")
        assert accept_res.status_code == 200

        receipt_res = await client.get(f"/v1/7004/receipt/{filing_id}.pdf")
        assert receipt_res.status_code == 200
        assert receipt_res.headers["content-type"] == "application/pdf"
        assert receipt_res.content.startswith(b"%PDF-1.")
        receipt_reader = PdfReader(BytesIO(receipt_res.content))
        assert len(receipt_reader.pages) == 2
        assert "ACCEPTED" in (receipt_reader.pages[0].extract_text() or "")
        assert "Acme Ventures LLC" in (receipt_reader.pages[1].extract_text() or "")


@pytest.mark.asyncio
async def test_expired_draft_preview_returns_410() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/7004/checkout-link",
            json={
                "entity_name": "Expiring LLC",
                "ein": "20-1234567",
                "form_code": "25",
                "tax_year": 2026,
                "address": {
                    "street": "10 Market St",
                    "city": "San Francisco",
                    "state": "CA",
                    "zip": "94105",
                },
                "receipt_email": "ops@expiring.com",
            },
        )
        filing_id = res.json()["filing_id"]
        token = res.json()["checkout_url"].rsplit("/", 1)[-1]

        assert isinstance(filing_store, InMemoryFilingStore)
        record = filing_store._by_filing_id[filing_id]
        record.expires_at = record.created_at - timedelta(seconds=1)

        pdf_res = await client.get(f"/v1/7004/preview/{token}.pdf")
        assert pdf_res.status_code == 410


def test_supabase_store_key_headers() -> None:
    sb_secret_store = SupabaseFilingStore("https://example.supabase.co", "sb_secret_abc123")
    assert sb_secret_store._headers["apikey"] == "sb_secret_abc123"
    assert "Authorization" not in sb_secret_store._headers

    jwt_store = SupabaseFilingStore("https://example.supabase.co", "eyJhbGciOiJIUzI1NiJ9.payload.sig")
    assert jwt_store._headers["apikey"].startswith("eyJ")
    assert jwt_store._headers["Authorization"] == "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"
