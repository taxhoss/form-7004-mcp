# External MCP Registry Distribution & Sync Tracker

Single source of truth for publishing and keeping **TaxHoss (`taxhoss/form-7004-mcp`)** synchronized across external MCP registries whenever `/api/mcp`, tool schemas, pricing (`$9` / `$5`), or IRS MeF launch status changes.

> **Canonical Source of Truth:**
> - Remote MCP Endpoint: `https://www.taxhoss.com/api/mcp`
> - Well-Known Metadata: `https://www.taxhoss.com/.well-known/mcp.json`
> - Full Tool Schemas: `https://www.taxhoss.com/mcp-spec.json`
> - Official Registry Manifest: `server.json` (this repo)
> - Glama Ownership Manifest: `glama.json` (maintainer: `taxhoss`)

---

## Registry Status Table

| Registry | Submission URL | Sync Mode | Live Listing URL | Status | Last Synced |
|---|---|---|---|---|---|
| **Official MCP Registry** *(feeds PulseMCP)* | https://registry.modelcontextprotocol.io (`mcp-publisher publish`) | `mcp-publisher` CLI (`server.json`) | https://registry.modelcontextprotocol.io/v0/servers?search=taxhoss | **Pending re-publish (`v0.5.0`)** | 2026-12-15 |
| **Glama** | https://glama.ai/mcp/servers | Auto from GitHub (`README.md` + `glama.json`) | https://glama.ai/mcp/connectors/com.taxhoss/taxhoss-tax-extensions | **Live (click Re-sync for `v0.5.0` TDQS refresh)** | 2026-12-15 |
| **MCPMarket** | https://mcpmarket.com | Paid-only ($29 repo / $69 remote) | — | Skipped (Paid Only) | 2026-12-13 |
| **Smithery** | https://www.smithery.ai/future | Discontinued self-serve (curated Arcade directory only as of Oct 31, 2026) | — | Closed to Self-Serve | 2026-12-14 |
| **LobeHub** | https://lobehub.com/mcp | `@lobehub/market-cli` (`lhm.plugin.json`) | https://lobehub.com/mcp/taxhoss-form-7004-mcp *(processing)* | Pending sync (`v0.5.0`) | 2026-12-15 |
| **Awesome MCP Servers (`mcpservers.org`)** | https://mcpservers.org/submit | Web form (`io.github.taxhoss/form-7004-mcp` + remote `/api/mcp`) | Pending approval | **Submitted (Free)** | 2026-12-16 |
| **llms.txt Hub (`llmstxthub.com`)** | https://github.com/thedaviddias/llms-txt-hub/pull/3387 | Fork PR (`taxhoss/llms-txt-hub`, supersedes `#3386`; CodeRabbit 5/5) | Pending maintainer merge | **Submitted (PR #3387)** | 2026-12-16 |

### Official MCP Registry CLI Commands (`mcp-publisher`)

```bash
# 1. Validate server.json locally
mcp-publisher validate

# 2. Authenticate with GitHub (owner of github.com/taxhoss/form-7004-mcp)
mcp-publisher login github

# 3. Publish / update listing on registry.modelcontextprotocol.io
mcp-publisher publish
```

---

## Copy-Paste Submission Kit

Use these exact fields when submitting to Glama, MCPMarket, Smithery, and LobeHub:

- **Display Name:** `TaxHoss — IRS Form 7004 & Form 4868 Tax Extensions`
- **Short Description (95 chars, ≤120 chars):**
  `IRS Form 7004 ($9) & 4868 ($5) tax extension validator & hosted filing MCP server (pre-launch).`
- **Full Description:**
  `TaxHoss.com is a flat-fee IRS tax extension hub for humans and AI agents offering a live, zero-auth Streamable HTTP MCP server (https://www.taxhoss.com/api/mcp) with 8 tools for IRS Form 7004 business extensions ($9 flat: Form 1065 Code 09, Form 1120-S Code 25, Form 1120 Code 12) and Form 4868 individual / Single-Member LLC extensions ($5 flat). Includes free stateless validation, 4-character IRS Business Name Control derivation, MeF rejection code lookup, and 30-minute expiring hosted TLS review handoff with explicit IRC §7216 consent (SSN and payment are strictly isolated from AI chat). Pre-launch live validator & sandbox pending IRS e-Services / MeF ATS production certification.`
- **Tags / Categories:** `tax`, `irs`, `form-7004`, `form-4868`, `accounting`, `compliance`, `finance`, `mcp`
- **Remote Endpoint URL (`streamable-http`):** `https://www.taxhoss.com/api/mcp`
- **Homepage URL:** `https://www.taxhoss.com/`
- **Documentation URL:** `https://www.taxhoss.com/chatbot-form-7004-4868`
- **Privacy / Security URL:** `https://www.taxhoss.com/mef-security-and-privacy`
- **Repository URL:** `https://github.com/taxhoss/form-7004-mcp`
- **Well-Known Metadata URL:** `https://www.taxhoss.com/.well-known/mcp.json`
- **OpenAPI / MCP Spec URLs:** `https://www.taxhoss.com/mcp-spec.json` · `https://www.taxhoss.com/openapi.json`

---

## Launch-Day Flip Checklist (When IRS MeF ATS Certification Goes Live)

Update these 4 places in lockstep the day Production ETIN activation is confirmed:

1. **Remove `(pre-launch)` from `server.json`** (`description`) and bump `"version"` (e.g., `"1.0.0"`), then run `mcp-publisher publish` to update the Official MCP Registry and PulseMCP.
2. **Update the compliance callout in `README.md`** from `Pre-Launch / Live Stateless Validator & Sandbox` to Authorized IRS e-file Provider status and change tool modes from `Sandbox` to `Production`.
3. **Update `hosstax` canonical discovery files** (`public/.well-known/mcp.json`, `public/mcp-spec.json`, `public/llms.txt`, `public/llms-full.txt`) from `pre-launch-pending-irs-mef-certification` to live production status.
4. **Re-sync external listings** on Glama, Smithery, MCPMarket, and LobeHub (update the **Last Synced** column and **Live Listing URL** in the table above).
