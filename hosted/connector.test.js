import test from "node:test";
import assert from "node:assert/strict";
import { build } from "esbuild";
import { Miniflare, Response } from "miniflare";
import { createHash } from "node:crypto";
test("OAuth with two independent grants and read only MCP", async (t) => {
  const script = (
    await build({
      entryPoints: ["index.js"],
      bundle: true,
      format: "esm",
      platform: "node",
      external: ["cloudflare:*"],
      write: false,
    })
  ).outputFiles[0].text;
  const origin = "https://mcp.hypertxt.ai";
  const mf = new Miniflare({
    modules: true,
    script,
    compatibilityDate: "2026-08-06",
    compatibilityFlags: ["nodejs_compat", "global_fetch_strictly_public"],
    kvNamespaces: ["OAUTH_KV"],
    ratelimits: {
      AUTH_LIMIT: { namespace_id: "241212", simple: { limit: 60, period: 60 } },
    },
    outboundService: async (req) => {
      assert.equal(req.method, "GET");
      assert.equal(new URL(req.url).origin, "https://app.hypertxt.ai");
      const id = req.headers.get("authorization").endsWith("a") ? 1 : 2;
      return Response.json(
        req.url.endsWith("/billing/status")
          ? { article_credits: id }
          : [{ id, name: "demo", private: "secret" }],
      );
    },
  });
  t.after(() => mf.dispose());
  const call = (path, init) =>
    mf.dispatchFetch(origin + path, { redirect: "manual", ...init });
  assert.equal((await call("/mcp")).status, 401);
  const redirect_uri = "https://client.example/callback";
  const reg = await call("/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      redirect_uris: [redirect_uri],
      client_name: "<example>",
      token_endpoint_auth_method: "none",
    }),
  });
  assert.equal(reg.status, 201);
  const { client_id } = await reg.json();
  const code_verifier = "x".repeat(48);
  const params = new URLSearchParams({
    response_type: "code",
    client_id,
    redirect_uri,
    scope: "mcp:read",
    state: "test",
    resource: origin + "/mcp",
    code_challenge: createHash("sha256")
      .update(code_verifier)
      .digest("base64url"),
    code_challenge_method: "S256",
  });
  async function grant(letter) {
    const consent = await call("/authorize?" + params);
    const html = await consent.text();
    assert.equal(consent.status, 200, html.slice(0, 100));
    assert(!html.includes("<example>"));
    const handle = html.match(/name="handle" value="([^"]+)"/)[1];
    const headers = {
      Cookie: consent.headers.get("set-cookie").split(";")[0],
      Origin: origin,
    };
    const body = new URLSearchParams({
      decision: "approve",
      key: "htx_" + letter.repeat(43),
      handle,
    });
    const approved = await call("/authorize", {
      method: "POST",
      headers,
      body,
    });
    assert.equal(approved.status, 303, await approved.text());
    assert.equal(
      (await call("/authorize", { method: "POST", headers, body })).status,
      400,
    );
    const code = new URL(approved.headers.get("location")).searchParams.get(
      "code",
    );
    const token = await call("/token", {
      method: "POST",
      body: new URLSearchParams({
        grant_type: "authorization_code",
        code,
        code_verifier,
        client_id,
        redirect_uri,
        resource: origin + "/mcp",
      }),
    });
    assert.equal(token.status, 200);
    return (await token.json()).access_token;
  }
  const a = await grant("a"),
    b = await grant("b");
  const rpc = async (token, method, params = {}) => {
    const res = await call("/mcp", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json, text/event-stream",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
    });
    assert.equal(res.status, 200);
    return (await res.json()).result;
  };
  const { tools } = await rpc(a, "tools/list");
  assert.equal(tools.length, 8);
  assert(tools.every((tool) => tool.annotations.readOnlyHint));
  for (const [token, id] of [
    [a, 1],
    [b, 2],
    [a, 1],
  ]) {
    const result = await rpc(token, "tools/call", {
      name: "list_projects",
      arguments: {},
    });
    assert.deepEqual(JSON.parse(result.content[0].text), [
      { id, name: "demo" },
    ]);
  }
  assert(
    (await rpc(a, "tools/call", { name: "publish_article", arguments: {} }))
      .isError,
  );
});
