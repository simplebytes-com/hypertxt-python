import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { WebStandardStreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js";
import { z } from "zod";

const id = z.number().int().positive().max(Number.MAX_SAFE_INTEGER);
const project = { project_id: id.optional() };
const limit = z.number().int().min(1).max(50).default(20);
const pick = (data, keys) =>
  Object.fromEntries(
    keys
      .split(" ")
      .filter((k) => Object.hasOwn(data, k))
      .map((k) => [k, data[k]]),
  );
const tools = [
  [
    "account_status",
    "Show the account plan, subscription status, and remaining generation credits.",
    {},
    "/billing/status",
    "plan status subscription_status article_credits keyword_credits content_idea_credits",
  ],
  [
    "list_projects",
    "List the Hypertxt projects available to this API key.",
    {},
    "/projects",
    "id name domain language status",
  ],
  [
    "list_workflows",
    "List article templates, optionally restricted to one project.",
    { ...project, limit },
    "/workflows",
    "id project_id name description mode",
  ],
  [
    "list_articles",
    "List articles.",
    { ...project, limit },
    "/articles",
    "id project_id title status primary_keyword updated_at",
  ],
  [
    "get_article",
    "Retrieve an article.",
    { article_id: id },
    "/articles",
    "id project_id title outline content status primary_keyword updated_at",
  ],
  [
    "list_integrations",
    "Connected publishing destinations (names only)",
    project,
    "/integrations",
    "name",
  ],
  [
    "list_gsc_connections",
    "Search Console connections.",
    { project_id: id },
    "/search-console/connections",
    "id project_id site_url status last_synced_at",
  ],
  [
    "query_gsc",
    "Search Console performance for connected properties",
    {
      project_id: id,
      connection_id: id.optional(),
      group_by: z.enum(["query", "page", "query_page"]).optional(),
      limit,
    },
    "/search-console/performance",
    "project_id connection_id site_url date_start date_end data_source group_by rows",
  ],
];
export async function read(key, path, params = {}) {
  const url = new URL(path, "https://app.hypertxt.ai");
  if (url.origin !== "https://app.hypertxt.ai") throw Error("origin");
  for (const [k, v] of Object.entries(params))
    if (v !== undefined) url.searchParams.set(k, String(v));
  const res = await fetch(url, {
    headers: {
      Authorization: "Bearer " + key,
      Accept: "application/json",
      "User-Agent": "hypertxt-hosted-mcp/1.0",
    },
    redirect: "manual",
    signal: AbortSignal.timeout(15000),
  });
  if (!res.ok || !res.headers.get("content-type")?.includes("application/json"))
    throw Error("Hypertxt API");
  return res.json();
}
export const apiHandler = {
  async fetch(req, env, ctx) {
    if (!ctx.auth?.scope.includes("mcp:read") || !ctx.props?.key)
      return new Response(null, { status: 403 });
    if (req.method !== "POST")
      return new Response(null, { status: 405, headers: { Allow: "POST" } });
    const server = new McpServer({ name: "hypertxt", version: "1.0.0" });
    for (const [name, description, inputSchema, path, fields] of tools) {
      server.registerTool(
        name,
        {
          description,
          inputSchema,
          annotations: {
            readOnlyHint: true,
            destructiveHint: false,
            idempotentHint: true,
            openWorldHint: true,
          },
        },
        async (args) => {
          try {
            const { article_id, ...params } = args;
            const result = await read(
              ctx.props.key,
              article_id ? path + "/" + article_id : path,
              params,
            );
            const value = Array.isArray(result)
              ? result.map((r) => pick(r, fields))
              : pick(result, fields);
            return { content: [{ type: "text", text: JSON.stringify(value) }] };
          } catch {
            return {
              isError: true,
              content: [{ type: "text", text: "Hypertxt API request failed." }],
            };
          }
        },
      );
    }
    const transport = new WebStandardStreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
      enableJsonResponse: true,
    });
    await server.connect(transport);
    return transport.handleRequest(req);
  },
};
