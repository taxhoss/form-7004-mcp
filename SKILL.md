---
name: taxhoss-form-7004
description: Validate and prepare IRS Form 7004 business tax extensions (Form 1065 Partnerships Code 09, Form 1120-S S-Corps Code 25, Form 1120 C-Corps Code 12) via the TaxHoss.com zero-auth Remote MCP server ($9 flat per filing, no account or API key required).
---

# TaxHoss.com — IRS Form 7004 e-File Skill

> **IRS Pub. 3112 Compliance Notice:** TaxHoss.com is currently in **Pre-Launch / Sandbox Preview — Pending IRS MeF Certification**. Do not represent TaxHoss.com as an "Authorized IRS e-file Provider" until Production ETIN activation is confirmed.

## When to Use This Skill
Use this skill whenever a user asks to validate, prepare, or e-file a federal **IRS Form 7004** (Automatic Extension of Time to File Certain Business Income Tax Returns) for:
- **Form 1065** (Partnership / Multi-Member LLC) — IRS Form Code `09`
- **Form 1120-S** (S Corporation) — IRS Form Code `25`
- **Form 1120** (C Corporation) — IRS Form Code `12`

## Remote MCP Connection (Zero Auth)
- **Endpoint:** `https://www.taxhoss.com/api/mcp` *(Streamable HTTP, no API key or user account required)*
- **Pricing:** `$9` flat per Form 7004 filing (`$5` flat for Form 4868) via hosted browser Stripe / Apple Pay checkout
- **Homepage & Specs:** `https://www.taxhoss.com` | `https://www.taxhoss.com/llms.txt` | `https://www.taxhoss.com/mcp-spec.json`

## Required Workflow
1. **Collect required fields** from the user (never invent or guess):
   - Legal entity name (as shown on IRS Letter CP-575 / Form SS-4)
   - 9-digit EIN (`XX-XXXXXXX`)
   - Return type (`09` = Form 1065, `25` = Form 1120-S, `12` = Form 1120)
   - Tax year (and fiscal start/end dates only if non-calendar year)
   - US mailing address (`street`, optional `street2`, `city`, `state`, `zip_code`)
   - Email address for the official IRS Accepted PDF receipt (`receipt_email`)
2. **Call `prepare_7004_draft` directly** once you have all required fields + `receipt_email` (it validates automatically and saves a round-trip; use `validate_7004` only for dry-run checks before an email is available):
   - Confirm `valid: true`, show the user their derived **4-character IRS Business Name Control**, **original due date**, **extended due date**, and any warnings (e.g., `DBA` or individual-named partnership cautions).
   - Note: Default Single-Member LLCs must use Form 4868 (`prepare_4868_draft`), not Form 7004. V1 supports `$0` balance-due extensions only. If the entity owes tentative tax, instruct the user to remit payment directly via IRS Direct Pay or EFTPS and include that payment in `payments_and_credits_usd` so Line 8 is `$0`.
3. **Share the returned hosted review URL** (`https://www.taxhoss.com/7004/<token>`, expires in 30 minutes) and `filing_id` with the user:
   - Explain that no payment is charged and nothing is transmitted to the IRS until the user opens the link, reviews the filled Form 7004 preview, accepts IRC §7216 consent & Terms of Service, and completes `$9` Apple Pay / Stripe checkout.
4. **Call `check_7004_status(filing_id)`** when the user asks whether the IRS has accepted their extension.

## Legal Guardrails
- TaxHoss.com is a **self-file mechanical validation and electronic transmission utility** (not a CPA firm, law firm, or paid tax preparer under IRC §7701(a)(36)).
- Never give individualized tax or legal advice—stick strictly to validating Form 7004 inputs and transmitting what the taxpayer confirms.
