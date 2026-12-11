import json
from datetime import timedelta

import httpx
import pytest

from app.main import app
from app.mcp_server import mcp
from app.store import filing_store


@pytest.fixture(autouse=True)
def reset_store() -> None:
    filing_store.clear()


@pytest.mark.asyncio
async def test_rest_full_sandbox_lifecycle() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.json()["sandbox_mode"] is True

        payload = {
            "entity_name": "Acme Ventures LLC",
            "ein": "84-1234567",
            "form_code": "09",
            "tax_year": 2026,
            "address": {
                "street": "100 Main St",
                "city": "Austin",
                "state": "TX",
                "zip": "78701",
            },
        }

        val_res = await client.post("/v1/7004/validate", json=payload)
        assert val_res.status_code == 200
        assert val_res.json()["valid"] is True
        assert val_res.json()["derived_name_control"] == "ACME"

        checkout_res = await client.post(
            "/v1/7004/checkout-link",
            json={**payload, "receipt_email": "founder@acme.com"},
        )
        assert checkout_res.status_code == 200
        checkout = checkout_res.json()
        assert checkout["price_usd"] == 9
        assert checkout["checkout_url"].startswith("https://taxhoss.com/7004/tk_")
        filing_id = checkout["filing_id"]

        status_pending = await client.get(f"/v1/7004/status/{filing_id}")
        assert status_pending.status_code == 200
        assert status_pending.json()["status"] == "pending_payment"

        accepted = await client.post(f"/v1/7004/sandbox/{filing_id}/accept")
        assert accepted.status_code == 200
        acc_data = accepted.json()
        assert acc_data["status"] == "irs_accepted"
        assert len(acc_data["irs_submission_id"]) == 20

        status_done = await client.get(f"/v1/7004/status/{filing_id}")
        assert status_done.status_code == 200
        assert status_done.json()["status"] == "irs_accepted"


@pytest.mark.asyncio
async def test_checkout_link_lazy_expiration() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/7004/checkout-link",
            json={
                "entity_name": "Expiring Corp",
                "ein": "20-1234567",
                "form_code": "12",
                "tax_year": 2026,
                "address": {
                    "street": "500 Pine St",
                    "city": "Seattle",
                    "state": "WA",
                    "zip": "98101",
                },
                "receipt_email": "ops@expiring.com",
            },
        )
        filing_id = res.json()["filing_id"]

        # Force expiration in the past
        record = filing_store._by_filing_id[filing_id]
        record.expires_at = record.created_at - timedelta(seconds=1)

        status = await client.get(f"/v1/7004/status/{filing_id}")
        assert status.status_code == 200
        assert status.json()["status"] == "expired"


def _parse_mcp_response(response: httpx.Response) -> dict:
    """Handle either direct application/json or text/event-stream MCP responses."""
    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        return response.json()
    for line in response.text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[len("data: "):])
    raise AssertionError(f"Unexpected MCP response ({content_type}): {response.text}")


@pytest.mark.asyncio
async def test_streamable_http_mcp_tools_end_to_end() -> None:
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    async with mcp.session_manager.run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. MCP initialize
            init_resp = await client.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "pytest-mcp-client", "version": "1.0.0"},
                    },
                },
            )
            assert init_resp.status_code == 200
            init_data = _parse_mcp_response(init_resp)
            assert init_data["result"]["serverInfo"]["name"] == "taxhoss-form-7004"

            # 2. MCP tools/list
            list_resp = await client.post(
                "/mcp/",
                headers=headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert list_resp.status_code == 200
            tool_names = {t["name"] for t in _parse_mcp_response(list_resp)["result"]["tools"]}
            assert tool_names == {"validate_7004", "create_checkout_link", "check_status"}

            # 3. MCP tools/call -> validate_7004
            val_resp = await client.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "validate_7004",
                        "arguments": {
                            "entity_name": "The Meadowbrook Company",
                            "ein": "84-1234567",
                            "form_code": "25",
                            "tax_year": 2026,
                            "street": "200 Oak Ave",
                            "city": "Denver",
                            "state": "CO",
                            "zip_code": "80202",
                        },
                    },
                },
            )
            assert val_resp.status_code == 200
            val_body = _parse_mcp_response(val_resp)["result"]
            val_parsed = json.loads(val_body["content"][0]["text"])
            assert val_parsed["valid"] is True
            assert val_parsed["derived_name_control"] == "MEAD"

            # 4. MCP tools/call -> create_checkout_link
            link_resp = await client.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "create_checkout_link",
                        "arguments": {
                            "entity_name": "The Meadowbrook Company",
                            "ein": "84-1234567",
                            "form_code": "25",
                            "tax_year": 2026,
                            "street": "200 Oak Ave",
                            "city": "Denver",
                            "state": "CO",
                            "zip_code": "80202",
                            "receipt_email": "owner@meadowbrook.com",
                        },
                    },
                },
            )
            assert link_resp.status_code == 200
            link_parsed = json.loads(_parse_mcp_response(link_resp)["result"]["content"][0]["text"])
            assert link_parsed["price_usd"] == 9
            assert link_parsed["checkout_url"].startswith("https://taxhoss.com/7004/tk_")
            filing_id = link_parsed["filing_id"]

            # 5. MCP tools/call -> check_status
            status_resp = await client.post(
                "/mcp/",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "check_status",
                        "arguments": {"filing_id": filing_id},
                    },
                },
            )
            assert status_resp.status_code == 200
            status_parsed = json.loads(_parse_mcp_response(status_resp)["result"]["content"][0]["text"])
            assert status_parsed["filing_id"] == filing_id
            assert status_parsed["status"] == "pending_payment"
