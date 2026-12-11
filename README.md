# TaxHoss.com — Remote MCP Server & Form 7004 Validation Engine

Zero-auth Remote MCP server (Streamable HTTP) and REST API powering **TaxHoss.com** IRS Form 7004 business tax extensions (Form 1065 Code `09`, Form 1120-S Code `25`, Form 1120 Code `12`).

> **IRS Pub. 3112 Compliance Notice:** `SANDBOX_MODE=true` by default until IRS e-Services e-File Application approval, ATS certification, and Production ETIN activation. No live IRS MeF transmissions occur in sandbox mode.

## Tools & Endpoints

| MCP Tool | REST Endpoint | Description |
|---|---|---|
| `validate_7004` | `POST /v1/7004/validate` | Stateless validation of EIN prefix, IRS 4-character Name Control, US address/MeF lengths, Form Code, due dates, and $0 balance-due V1 rules. Persists zero PII. |
| `create_checkout_link` | `POST /v1/7004/checkout-link` | Validates and creates a 30-minute expiring mobile review & checkout URL (`https://taxhoss.com/7004/<token>`). |
| `check_status` | `GET /v1/7004/status/{filing_id}` | Polls filing state (`pending_payment`, `expired`, `paid_queued`, `transmitted_to_irs`, `irs_accepted`, `irs_rejected`). |

- **Remote MCP Streamable HTTP endpoint:** `/mcp`
- **Health check:** `GET /health`

## Local Setup & Tests

```bash
python -m venv .venv
.venv/Scripts/activate   # Windows
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8080
```

## Deploy to GCP Cloud Run

```bash
gcloud run deploy taxhoss-mcp \
  --source . \
  --region us-east1 \
  --allow-unauthenticated \
  --set-env-vars SANDBOX_MODE=true,CHECKOUT_BASE_URL=https://taxhoss.com
```
