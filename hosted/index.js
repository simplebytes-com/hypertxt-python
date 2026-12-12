import OAuthProvider from "@cloudflare/workers-oauth-provider";
import { apiHandler, read } from "./tools.js";
const escape = (s) =>
  String(s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const scope = "mcp:read";
function page(d, handle) {
  const client = escape(d.clientName);
  return `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Connect Hypertxt</title>
 <style>body{max-width:38rem;margin:5vh auto;padding:1rem;font:17px/1.5 system-ui;color:#17233a;overflow-wrap:anywhere}input,button{padding:.75rem;font:inherit;border:1px solid #899;border-radius:8px}input{width:93%}button:first-of-type{background:#193472;color:white}</style>
 <h1>Connect Hypertxt to ${client}</h1>
 <p>${d.clientDomain ? escape(d.clientDomain) : "This app registered itself; its name is not verified."} → <strong>${escape(d.redirectHost)}</strong></p>
 ${d.redirectIsLoopback ? "<p>This sends access to an app on your computer. Continue only if you just started signing in from it.</p>" : ""}
 <p>${client} will be able to <b>read</b> your Hypertxt account (mcp:read)</p>
 <ul><li>Your plan and remaining article credits</li><li>Your projects and article templates</li><li>Your articles, including titles, outlines and full content</li><li>Connected publishing destinations (names only)</li><li>Search Console performance for connected properties</li></ul>
 <p>${client} cannot generate articles, spend credits, change article status, refresh Search Console or publish.</p>
 <form method="post" action="/authorize"><input type="hidden" name="handle" value="${escape(handle)}">
 <label>Hypertxt API key<input name="key" type="password" placeholder="htx_…" autocomplete="off" required maxlength="100"></label>
 <p>Create a key in Hypertxt → Account → Automation. Keys are account-wide. Your key is stored encrypted and is used only to make read requests on your behalf. Revoke it in Hypertxt at any time to disconnect.</p>
 <button name="decision" value="approve">Connect read-only access</button> <button name="decision" value="deny" formnovalidate>Cancel</button></form>`;
}
const defaultHandler = {
  async fetch(req, env) {
    const oauth = env.OAUTH_PROVIDER;
    if (new URL(req.url).pathname != "/authorize")
      return new Response(null, { status: 404 });
    try {
      if (req.method === "GET") {
        const request = await oauth.parseAuthRequest(req);
        if (
          !request.codeChallenge ||
          request.codeChallengeMethod !== "S256" ||
          request.scope.some((s) => s !== scope)
        )
          return new Response("S256 PKCE and mcp:read required", {
            status: 400,
          });
        const d = await oauth.describeConsent(request);
        const consent = await oauth.beginConsent(request);
        consent.headers.set("Content-Type", "text/html; charset=utf-8");
        consent.headers.set(
          "Content-Security-Policy",
          "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        );
        consent.headers.set("Referrer-Policy", "no-referrer");
        consent.headers.set("Cache-Control", "no-store");
        return new Response(page(d, consent.handle), {
          headers: consent.headers,
        });
      }
      if (
        req.method !== "POST" ||
        req.headers.get("Origin") !== new URL(req.url).origin
      )
        return new Response(null, { status: 403 });
      const form = await req.formData(),
        handle = String(form.get("handle"));
      if (form.get("decision") !== "approve") {
        const denied = await oauth.denyConsent(req, handle);
        return new Response(null, { status: 303, headers: denied.headers });
      }
      const key = String(form.get("key"));
      if (!/^htx_[a-zA-Z0-9_-]{43}$/.test(key))
        return new Response(
          "That doesn't look like a Hypertxt key. Keys start with htx_.",
          { status: 400 },
        );
      const approved = await oauth.approveConsent(req, handle, {
        scope: [scope],
      });
      try {
        const result = await read(key, "/billing/status");
        if (typeof result.article_credits !== "number") throw Error();
      } catch {
        return new Response(
          "Hypertxt didn't accept this key. It may have expired or been revoked. Create a new key and try again.",
          { status: 403 },
        );
      }
      const { redirectTo } = await oauth.completeAuthorization({
        request: approved.request,
        userId: crypto.randomUUID(),
        metadata: {},
        scope: [scope],
        props: { key },
      });
      approved.headers.set("Location", redirectTo);
      return new Response(null, { status: 303, headers: approved.headers });
    } catch {
      return new Response("Invalid authorization request", { status: 400 });
    }
  },
};
export function provider(origin) {
  return new OAuthProvider({
    apiRoute: "/mcp",
    apiHandler,
    defaultHandler,
    authorizeEndpoint: "/authorize",
    tokenEndpoint: "/token",
    clientRegistrationEndpoint: "/register",
    scopesSupported: [scope],
    requiredScopes: [scope],
    resourceMetadata: {
      resource: origin + "/mcp",
      authorization_servers: [origin],
    },
    accessTokenTTL: 1800,
    refreshTokenTTL: 604800,
    allowTokenExchangeGrant: false,
  });
}
const origin = "https://mcp.hypertxt.ai";
const service = provider(origin);
export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.origin !== origin) return new Response(null, { status: 404 });
    if (["/authorize", "/register", "/token"].includes(url.pathname)) {
      const { success } = await env.AUTH_LIMIT.limit({
        key: req.headers.get("CF-Connecting-IP") || "unknown",
      });
      if (!success) return new Response(null, { status: 429 });
    }
    return service.fetch(req, env, ctx);
  },
};
