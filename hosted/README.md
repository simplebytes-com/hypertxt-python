# Hosted MCP

The Worker serves https://mcp.hypertxt.ai/mcp. The account key is supplied on the authorization origin only. Cloudflare OAuth encrypts grant props using token-derived key material. No key belongs in metadata, URLs, telemetry or Worker configuration. Revoke the dedicated API key in Hypertxt to prevent subsequent account reads. The upstream credential is account-wide. The separate hosted tool allowlist permits only GET requests to fixed routes and selects response fields. Never expose the local Python HTTP server.

Run npm ci, npm test and wrangler deploy --dry-run. Set CLOUDFLARE_ACCOUNT_ID to the Simple Bytes account before wrangler deploy. The OAuth KV binding is dedicated to this service. On an incident, remove the custom domain binding for this Worker or roll back to the last verified version. Do not copy grants into other environments.

The Miniflare test runs real OAuth registration, S256 consent, code exchange and authenticated tools against a simulated upstream for two independent keys. No real account data is used.
