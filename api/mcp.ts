import type { VercelRequest, VercelResponse } from '@vercel/node';
import { runPreflight } from '../lib/preflight.js';
import { resolveLiveAlternatives } from '../lib/wellknown.js';

export const MCP_PROTOCOL_VERSION = '2025-03-26';
export const MCP_SERVER_INFO = { name: 'mcp-preflight', version: '1.0.0' } as const;

export const MCP_TOOLS = [
  {
    name: 'preflight_check',
    description:
      'Audit a pasted mcp.json config against Wellknown. Returns per-server verdicts (block, review, pass, unindexed), 30-day reliability, and tool-surface/auth history.',
    inputSchema: {
      type: 'object',
      properties: {
        configJson: {
          type: 'string',
          description: 'The mcp.json file contents as a JSON string.',
        },
        mcpServers: {
          type: 'object',
          description: 'The mcpServers object, if not passing configJson.',
          additionalProperties: { type: 'object' },
        },
      },
      anyOf: [{ required: ['configJson'] }, { required: ['mcpServers'] }],
    },
  },
  {
    name: 'find_live_replacement',
    description:
      'Find live, Wellknown-observed MCP servers that can replace a broken or drifting one for a stated need.',
    inputSchema: {
      type: 'object',
      properties: {
        need: {
          type: 'string',
          description: 'What the replacement must do, in plain words.',
        },
        excludeHandle: {
          type: 'string',
          description:
            'A Wellknown handle to leave out of the results, such as the server being replaced.',
        },
      },
      required: ['need'],
    },
  },
] as const;

type JsonRpcId = string | number | null;

export interface RpcOutcome {
  status: number;
  body?: unknown;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function success(id: JsonRpcId, result: unknown): RpcOutcome {
  return { status: 200, body: { jsonrpc: '2.0', id, result } };
}

function failure(
  id: JsonRpcId,
  code: number,
  message: string,
  data?: unknown
): RpcOutcome {
  return {
    status: 200,
    body: {
      jsonrpc: '2.0',
      id,
      error: data === undefined ? { code, message } : { code, message, data },
    },
  };
}

function parseError(): RpcOutcome {
  return {
    status: 400,
    body: { jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } },
  };
}

function toolResult(id: JsonRpcId, result: unknown): RpcOutcome {
  return success(id, {
    content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
    structuredContent: result,
  });
}

function toolError(id: JsonRpcId, message: string): RpcOutcome {
  return success(id, {
    content: [{ type: 'text', text: `Error: ${message}` }],
    isError: true,
  });
}

async function handleToolCall(id: JsonRpcId, params: unknown): Promise<RpcOutcome> {
  if (!isPlainObject(params)) {
    return failure(id, -32602, 'Invalid params: expected { name, arguments }.');
  }
  const name = typeof params.name === 'string' ? params.name : '';
  const args = isPlainObject(params.arguments) ? params.arguments : {};
  if (!name) return failure(id, -32602, 'Invalid params: missing tool name.');

  if (name === 'preflight_check') {
    const configJson = typeof args.configJson === 'string' ? args.configJson : undefined;
    const mcpServers = isPlainObject(args.mcpServers) ? args.mcpServers : undefined;
    if (configJson === undefined && mcpServers === undefined) {
      return failure(
        id,
        -32602,
        'preflight_check needs configJson (string) or mcpServers (object).'
      );
    }
    const raw = configJson !== undefined ? configJson : { mcpServers };
    try {
      return toolResult(id, await runPreflight(raw));
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unknown error';
      return toolError(id, message);
    }
  }

  if (name === 'find_live_replacement') {
    const need = typeof args.need === 'string' ? args.need.trim() : '';
    const excludeHandle =
      typeof args.excludeHandle === 'string' && args.excludeHandle.trim().length > 0
        ? args.excludeHandle.trim()
        : undefined;
    if (!need) {
      return failure(id, -32602, 'find_live_replacement needs a non-empty "need".');
    }
    try {
      return toolResult(id, await resolveLiveAlternatives(need, excludeHandle));
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unknown error';
      return toolError(id, message);
    }
  }

  return failure(id, -32602, `Unknown tool: ${name}`);
}

export async function processMcpRpc(rawBody: unknown): Promise<RpcOutcome> {
  let payload: unknown = rawBody;
  if (typeof rawBody === 'string') {
    const trimmed = rawBody.trim();
    if (!trimmed) return parseError();
    try {
      payload = JSON.parse(trimmed);
    } catch {
      return parseError();
    }
  }

  if (!isPlainObject(payload)) {
    return failure(null, -32600, 'Invalid Request');
  }

  const hasId = Object.prototype.hasOwnProperty.call(payload, 'id');
  const rawId = payload.id;
  const id: JsonRpcId =
    typeof rawId === 'string' || typeof rawId === 'number' ? rawId : null;
  const isNotification = !hasId || rawId === undefined;

  if (payload.jsonrpc !== '2.0' || typeof payload.method !== 'string') {
    return isNotification ? { status: 202 } : failure(id, -32600, 'Invalid Request');
  }

  if (isNotification) {
    return { status: 202 };
  }

  switch (payload.method) {
    case 'initialize':
      return success(id, {
        protocolVersion: MCP_PROTOCOL_VERSION,
        capabilities: { tools: {} },
        serverInfo: MCP_SERVER_INFO,
      });
    case 'ping':
      return success(id, {});
    case 'tools/list':
      return success(id, { tools: MCP_TOOLS });
    case 'tools/call':
      return handleToolCall(id, payload.params);
    default:
      return failure(id, -32601, `Method not found: ${payload.method}`);
  }
}

export default async function handler(
  req: VercelRequest,
  res: VercelResponse
): Promise<void> {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
  res.setHeader(
    'Access-Control-Allow-Headers',
    'Content-Type, Authorization, Mcp-Session-Id, MCP-Protocol-Version'
  );
  res.setHeader('Cache-Control', 'no-store');

  if (req.method === 'OPTIONS') {
    res.status(204).end();
    return;
  }
  if (req.method !== 'POST') {
    res.status(405).json({ error: 'The Streamable MCP endpoint accepts POST.' });
    return;
  }

  const outcome = await processMcpRpc(req.body);
  if (outcome.body === undefined) {
    res.status(outcome.status).end();
    return;
  }
  res.status(outcome.status).json(outcome.body);
}
