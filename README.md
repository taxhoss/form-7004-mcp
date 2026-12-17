# TaxHoss.com — IRS Form 7004 & Form 4868 MCP Server

**TaxHoss** is a flat-fee IRS tax extension hub for humans and AI agents offering a live, zero-auth Streamable HTTP MCP server (`https://www.taxhoss.com/api/mcp`) for **IRS Form 7004** business extensions (**$9 flat**: Form 1065 Code `09`, Form 1120-S Code `25`, Form 1120 Code `12`) and **IRS Form 4868** individual / default Single-Member LLC extensions (**$5 flat**), with no subscriptions or accounts required. Stateless validation persists zero PII, and sensitive taxpayer actions—including SSN entry, explicit IRC §7216 consent, and payment—are strictly isolated to an expiring hosted TLS browser review page on `taxhoss.com`.

> **IRS Pub. 3112 Compliance Status:** **Pre-Launch / Live Stateless Validator & Sandbox** — pending IRS e-Services e-File Application approval, MeF Assurance Testing System (ATS) certification, and Production ETIN activation. TaxHoss.com is not yet an Authorized IRS e-file Provider, and no live IRS MeF transmissions or charges occur in sandbox mode.

---

## Quick Connect (Zero Install — Remote MCP)

Connect directly to the public Streamable HTTP endpoint—no API key, account, or local runtime required:

- **Endpoint:** `https://www.taxhoss.com/api/mcp`
- **Transport:** `streamable-http` (MCP protocol `2025-03-26`)
- **Authentication:** Optional (zero-auth public access for validation, Name Control derivation, rejection lookup, and sandbox draft handoff)

### Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "taxhoss-tax-extensions": {
      "url": "https://www.taxhoss.com/api/mcp"
    }
  }
}
```

### Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "taxhoss-tax-extensions": {
      "type": "streamable-http",
      "url": "https://www.taxhoss.com/api/mcp"
    }
  }
}
```

### Claude Code (CLI)

```bash
claude mcp add --transport http taxhoss-tax-extensions https://www.taxhoss.com/api/mcp
```

### VS Code / Windsurf (`.vscode/mcp.json` or `~/.codeium/windsurf/mcp_config.json`)

```json
{
  "servers": {
    "taxhoss-tax-extensions": {
      "type": "http",
      "url": "https://www.taxhoss.com/api/mcp"
    }
  }
}
```

---

## Live 8-Tool Reference

All 8 tools below match the canonical discovery metadata in [`/.well-known/mcp.json`](https://www.taxhoss.com/.well-known/mcp.json) and full JSON Schemas in [`/mcp-spec.json`](https://www.taxhoss.com/mcp-spec.json).

| Tool | Scope | Mode / Price | Description |
|---|---|---|---|
| `validate_7004` | Form 7004 (1065 `09`, 1120-S `25`, 1120 `12`) | Live stateless · Free | Dry-run validator for Form 7004 business extensions (EIN, 4-char Name Control, MeF 35/22 address limits, IRC §7503 due dates) when `receipt_email` is not yet available. Persists zero PII. |
| `prepare_7004_draft` | Form 7004 Hosted Review | Sandbox · $9 flat at launch | Validates Form 7004 business inputs and creates a 30-minute expiring hosted review URL (`https://www.taxhoss.com/7004/<token>`) + opaque `filing_id` in one step where the taxpayer verifies Form 7004, grants IRC §7216 consent, and authorizes filing. *(Backward-compatible alias: `prepare_filing_draft`.)* |
| `check_7004_status` | Form 7004 Filing Status | Sandbox · Free | Polls Form 7004 business filing state by opaque `filing_id` (`pending_review`, `sandbox_preview`, `expired`, `paid_queued`, `transmitted_to_irs`, `irs_accepted`, `irs_rejected`) with structured rejection hints. *(Backward-compatible alias: `check_status`.)* |
| `validate_4868` | Form 4868 (Individual / Default SMLLC) | Live stateless · Free | Dry-run validator for individual / Single-Member LLC Form 4868 inputs, Individual Name Control, MeF address limits, and IRC §7503 April 15 → October 15 due dates. **Rejects any payload containing an SSN/ITIN.** |
| `prepare_4868_draft` | Form 4868 Hosted Review | Sandbox · $5 flat at launch | Validates Form 4868 inputs and creates a 30-minute encrypted hosted `/4868/<token>` URL in one step where the taxpayer enters their SSN/ITIN directly inside TLS, grants IRC §7216 consent, and authorizes $5 flat filing. Never pass an SSN in chat. |
| `check_4868_status` | Form 4868 Filing Status | Sandbox · Free | Polls Form 4868 filing status by opaque `filing_id` (sandbox prefix `sbx4868_`). Never returns SSNs. |
| `derive_name_control` | IRS Business Name Control | Live stateless · Free | Standalone lookup computing the 1–4 character IRS Business Name Control per IRS Pub. 4163 rules (leading `"The"`, `&`, `-`, punctuation stripping) to prevent `R0000-900-01` rejections. Persists zero PII. |
| `explain_reject_code` | IRS MeF Business Rules | Live stateless · Free | Standalone lookup returning structured cause and plain-English remediation steps for common IRS MeF Form 7004 and Form 4868 rejection codes (`R0000-900-01`, `R0000-901-01`, `R0000-500-01`, `F7004-001`, `F4868-001`). |

---

## Security & Zero-PII Architecture

- **Stateless Validation (`validate_7004`, `validate_4868`, `derive_name_control`, `explain_reject_code`):** Pure in-memory validation with zero database persistence and zero LLM training on taxpayer data.
- **Hosted Browser Trust Boundary:** `prepare_7004_draft` and `prepare_4868_draft` return a short-lived (30-minute TTL) `tok_` hosted review URL on `taxhoss.com`. Visual review, explicit IRC §7216 consent, and Stripe / Apple Pay payment occur strictly in the taxpayer's browser—never inside AI chat.
- **Strict SSN Isolation:** Form 4868 endpoints actively reject payloads containing SSNs or ITINs. SSNs are entered exclusively on the encrypted hosted TLS `/4868/<token>` review page.
- **Compliance Reference:** See [TaxHoss Security, Data Boundary & IRS MeF Compliance](https://www.taxhoss.com/mef-security-and-privacy) (IRS Pub. 4557, IRC §7216, IRS Pub. 3112).

---

## Free Web Tools, Filing Guides & Machine-Readable Specs

- **Homepage:** https://www.taxhoss.com/
- **Free Form 7004 Pre-Flight Checker:** https://www.taxhoss.com/form-7004-checker
- **Free IRS 4-Character Business Name Control Lookup:** https://www.taxhoss.com/irs-name-control
- **How to File an AI-Prepared Tax Extension (ChatGPT / Claude / Gemini):** https://www.taxhoss.com/file-ai-prepared-tax-extension
- **Upload & Transmit a Completed Form 7004 PDF (No Re-Typing):** https://www.taxhoss.com/transmit-form-7004-pdf
- **TurboTax Form 7004 Standalone Guide & Alternatives Under $10:** https://www.taxhoss.com/turbotax-form-7004-standalone
- **Multi-LLC Form 7004 Extensions ($9 Flat Each):** https://www.taxhoss.com/multi-llc-form-7004-extension
- **Form 1065 / 1120-S Late-Filing Penalty Calculator:** https://www.taxhoss.com/penalty-calculator
- **50-State Form 7004 Conformity Guide:** https://www.taxhoss.com/state-business-tax-extensions
- **2027 Form 7004 Deadlines Guide:** https://www.taxhoss.com/form-7004-deadlines
- **AI Agent & MCP Integration Guide:** https://www.taxhoss.com/chatbot-form-7004-4868
- **Hosted Form 7004 Upload / Review:** https://www.taxhoss.com/7004
- **Hosted Form 4868 Upload / Review:** https://www.taxhoss.com/4868
- **Well-Known MCP Metadata:** https://www.taxhoss.com/.well-known/mcp.json
- **Full MCP Tool Schemas:** https://www.taxhoss.com/mcp-spec.json
- **OpenAPI 3.1 Spec:** https://www.taxhoss.com/openapi.json
- **LLM Discovery Index:** https://www.taxhoss.com/llms.txt · https://www.taxhoss.com/llms-full.txt

---

## Local Python Development & Cloud Run

This repository also contains the Python FastAPI + `mcp` reference server, IRS Form 7004 PDF generator, and validation test suite used for local development and optional Cloud Run deployment.

### Local Setup & Tests

```bash
python -m venv .venv
.venv/Scripts/activate   # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8080
```

- Local Streamable HTTP endpoint: `POST http://localhost:8080/mcp`
- Local health check: `GET http://localhost:8080/health`

### Deploy to GCP Cloud Run

```bash
gcloud run deploy taxhoss-mcp \
  --source . \
  --region us-east1 \
  --allow-unauthenticated \
  --set-env-vars SANDBOX_MODE=true,CHECKOUT_BASE_URL=https://www.taxhoss.com
```
