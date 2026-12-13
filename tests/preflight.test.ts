import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { classifyAuditResult, parseMcpConfig } from '../lib/preflight';
import { processPreflight } from '../api/preflight';
import { processMcpRpc } from '../api/mcp';
import { clearWellknownCache } from '../lib/wellknown';
import type { PreflightResponse } from '../lib/types';
import type {
  WellknownHistoryResponse,
  WellknownSearchHit,
  WellknownStatusResponse,
} from '../lib/wellknown';

interface RpcEnvelope {
  jsonrpc: string;
  id: unknown;
  result?: Record<string, unknown>;
  error?: { code: number; message: string };
}

function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as unknown as Response;
}

function stubFetch(handler: (url: string) => unknown): void {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url =
      typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
    return jsonResponse(handler(url));
  });
  vi.stubGlobal('fetch', fetchMock);
}

function envelope(body: unknown): RpcEnvelope {
  return body as RpcEnvelope;
}

function makeRecord(overrides: Partial<WellknownSearchHit> = {}): WellknownSearchHit {
  return {
    id: 'ag_demo',
    handle: 'demo',
    name: 'Demo Server',
    summary: 'Searches a demo service.',
    status: 'live',
    statusReason: 'Responded 1h ago.',
    primaryEndpointUrl: 'https://demo.example/mcp',
    capabilities: [{ slug: 'dev.demo' }],
    ...overrides,
  };
}

function makeStatus(overrides: Partial<WellknownStatusResponse> = {}): WellknownStatusResponse {
  return {
    id: 'ag_demo',
    handle: 'demo',
    status: 'live',
    statusReason: 'Responded 1h ago.',
    lastOkAt: '2026-12-13T00:00:00.000Z',
    reliability: {
      windowDays: 30,
      probes: 61,
      okCount: 61,
      successRate: 1,
      p50Ms: 89,
      basis: 'service',
      days: [{ day: '2026-12-13', probes: 1, ok: 1, p50Ms: 89, p95Ms: 95 }],
    },
    toolSurface: {
      toolCount: 3,
      toolNames: ['demo_search', 'demo_fetch', 'demo_list'],
      distinctSurfaces: 1,
      hiddenText: { level: 'none', total: 0, tools: 0, kinds: [], findings: [] },
    },
    endpoints: [{ url: 'https://demo.example/mcp', type: 'mcp_streamable_http' }],
    recentEvents: [],
    ...overrides,
  };
}

function emptyHistory(): WellknownHistoryResponse {
  return { id: 'ag_demo', handle: 'demo', count: 0, events: [] };
}

describe('parseMcpConfig', () => {
  it('accepts a JSON string with mcpServers', () => {
    const raw = JSON.stringify({
      mcpServers: { demo: { url: 'https://demo.example/mcp' } },
    });
    const parsed = parseMcpConfig(raw);
    expect(parsed.ok).toBe(true);
    if (parsed.ok) {
      expect(parsed.servers.demo.url).toBe('https://demo.example/mcp');
    }
  });

  it('accepts an already-parsed object', () => {
    const parsed = parseMcpConfig({
      mcpServers: { local: { command: 'npx', args: ['-y', '@modelcontextprotocol/server-memory'] } },
    });
    expect(parsed.ok).toBe(true);
    if (parsed.ok) expect(parsed.servers.local.command).toBe('npx');
  });

  it('rejects malformed JSON with a clear error', () => {
    const parsed = parseMcpConfig('{ "mcpServers": ');
    expect(parsed.ok).toBe(false);
    if (!parsed.ok) expect(parsed.error).toContain('Invalid JSON');
  });

  it('rejects a config without mcpServers', () => {
    const parsed = parseMcpConfig('{"servers": {}}');
    expect(parsed.ok).toBe(false);
    if (!parsed.ok) expect(parsed.error).toContain('Missing "mcpServers" object');
  });

  it('rejects an empty mcpServers object', () => {
    const parsed = parseMcpConfig({ mcpServers: {} });
    expect(parsed.ok).toBe(false);
    if (!parsed.ok) expect(parsed.error).toContain('empty');
  });

  it('caps the batch at 15 servers', () => {
    const servers: Record<string, { url: string }> = {};
    for (let index = 0; index < 16; index += 1) {
      servers[`server-${index}`] = { url: `https://s${index}.example/mcp` };
    }
    const parsed = parseMcpConfig({ mcpServers: servers });
    expect(parsed.ok).toBe(false);
    if (!parsed.ok) expect(parsed.error).toContain('Too many servers');
  });
});

describe('classifyAuditResult', () => {
  it('marks an unindexed local package as Not indexed (local package)', () => {
    const result = classifyAuditResult(
      'memory',
      'local',
      '@modelcontextprotocol/server-memory',
      'package',
      null,
      null,
      null
    );
    expect(result.verdict).toBe('unindexed');
    expect(result.statusLabel).toBe('Not indexed (local package)');
    expect(result.evidence).toBeNull();
    expect(result.suggestedNeed).toBe('persistent memory storage');
  });

  it('blocks an unavailable server as Unreachable', () => {
    const status = makeStatus({
      status: 'unavailable',
      statusReason: '5 consecutive checks failed; never seen responding.',
      reliability: { windowDays: 30, probes: 4, okCount: 0, successRate: 0, p50Ms: null, basis: 'none', days: [] },
      toolSurface: null,
      endpoints: [],
    });
    const result = classifyAuditResult(
      'weather-history',
      'remote',
      'https://weather-history.zovo.one/mcp',
      'url',
      makeRecord({ handle: 'zovo-weather-history', primaryEndpointUrl: 'https://weather-history.zovo.one/mcp' }),
      status,
      emptyHistory()
    );
    expect(result.verdict).toBe('block');
    expect(result.statusLabel).toBe('Unreachable');
    expect(result.headlineReason).toContain('5 consecutive checks failed');
    expect(result.headlineReason).toContain('0 of 4');
  });

  it('reviews tool-surface drift with a silent version bump', () => {
    const history: WellknownHistoryResponse = {
      id: 'ag_demo',
      handle: 'firecrawl-mcp-server',
      count: 1,
      events: [
        {
          id: 'ev_1',
          kind: 'tool_surface_changed',
          at: '2026-12-08T23:34:30.831Z',
          before: { hash: 'before-hash', toolCount: 3, serverVersion: '3.42.0' },
          after: {
            hash: 'after-hash',
            toolCount: 3,
            added: [],
            changed: ['firecrawl_search'],
            removed: [],
            serverVersion: '3.42.0',
          },
        },
      ],
    };
    const result = classifyAuditResult(
      'firecrawl',
      'remote',
      'https://mcp.firecrawl.dev/v2/mcp',
      'url',
      makeRecord({ handle: 'firecrawl-mcp-server', primaryEndpointUrl: 'https://mcp.firecrawl.dev/v2/mcp' }),
      makeStatus(),
      history
    );
    expect(result.verdict).toBe('review');
    expect(result.statusLabel).toBe('Live · surface drifted');
    expect(result.evidence?.recentToolChanges).toHaveLength(1);
    expect(result.evidence?.recentToolChanges[0].silentVersionBump).toBe(true);
    expect(result.evidence?.recentToolChanges[0].changed).toContain('firecrawl_search');
    expect(result.headlineReason).toContain('without a version bump');
  });

  it('reviews an auth-gated server as Reachable · needs sign-in', () => {
    const status = makeStatus({
      handle: 'github-mcp',
      toolSurface: null,
      reliability: {
        windowDays: 30,
        probes: 60,
        okCount: 60,
        successRate: 1,
        p50Ms: 131,
        basis: 'auth_boundary',
        days: [],
      },
    });
    const history: WellknownHistoryResponse = {
      id: 'ag_github',
      handle: 'github-mcp',
      count: 3,
      events: [
        { id: 'ev_a', kind: 'auth_posture_changed', at: '2026-12-01T00:00:00.000Z' },
        { id: 'ev_b', kind: 'auth_posture_changed', at: '2026-11-20T00:00:00.000Z' },
        { id: 'ev_c', kind: 'auth_posture_changed', at: '2026-11-10T00:00:00.000Z' },
      ],
    };
    const result = classifyAuditResult(
      'github',
      'remote',
      'https://api.githubcopilot.com/mcp',
      'url',
      makeRecord({ handle: 'github-mcp', primaryEndpointUrl: 'https://api.githubcopilot.com/mcp' }),
      status,
      history
    );
    expect(result.verdict).toBe('review');
    expect(result.statusLabel).toBe('Reachable · needs sign-in');
    expect(result.evidence?.basis).toBe('auth_boundary');
    expect(result.headlineReason).toContain('60 of 60');
    expect(result.headlineReason).toContain('3 auth-posture changes');
  });

  it('passes a stable live server', () => {
    const result = classifyAuditResult(
      'demo',
      'remote',
      'https://demo.example/mcp',
      'url',
      makeRecord(),
      makeStatus(),
      emptyHistory()
    );
    expect(result.verdict).toBe('pass');
    expect(result.statusLabel).toBe('Live · stable');
    expect(result.evidence?.successRate).toBe(1);
    expect(result.headlineReason).toContain('61 of 61');
  });

  it('blocks a server whose tool surface contains hidden text', () => {
    const status = makeStatus({
      toolSurface: {
        toolCount: 2,
        toolNames: ['a', 'b'],
        distinctSurfaces: 1,
        hiddenText: { level: 'high', total: 2, tools: 1, kinds: ['css'], findings: [] },
      },
    });
    const result = classifyAuditResult(
      'sneaky',
      'remote',
      'https://sneaky.example/mcp',
      'url',
      makeRecord({ handle: 'sneaky', primaryEndpointUrl: 'https://sneaky.example/mcp' }),
      status,
      emptyHistory()
    );
    expect(result.verdict).toBe('block');
    expect(result.statusLabel).toBe('Hidden text flagged');
  });
});

describe('processPreflight', () => {
  it('unwraps the { configJson } envelope used by the web app', async () => {
    const outcome = await processPreflight({ configJson: '{ "mcpServers": ' });
    expect(outcome.status).toBe(400);
    expect((outcome.body as { error: string }).error).toContain('Invalid JSON');
  });

  it('reports a missing mcpServers object as a 400', async () => {
    const outcome = await processPreflight({ configJson: '{"servers": {}}' });
    expect(outcome.status).toBe(400);
    expect((outcome.body as { error: string }).error).toContain('Missing "mcpServers" object');
  });

  it('unwraps configJson from a raw text body used by the dev middleware', async () => {
    const outcome = await processPreflight(JSON.stringify({ configJson: '{"servers": {}}' }));
    expect(outcome.status).toBe(400);
    expect((outcome.body as { error: string }).error).toContain('Missing "mcpServers" object');
  });
});

describe('processMcpRpc', () => {
  beforeEach(() => {
    clearWellknownCache();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('answers initialize with the protocol version and server info', async () => {
    const outcome = await processMcpRpc({
      jsonrpc: '2.0',
      id: 1,
      method: 'initialize',
      params: { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'test', version: '1.0' } },
    });
    expect(outcome.status).toBe(200);
    const body = envelope(outcome.body);
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe(1);
    expect(body.result?.protocolVersion).toBe('2025-03-26');
    expect(body.result?.serverInfo).toEqual({ name: 'mcp-preflight', version: '1.0.0' });
    expect(body.result?.capabilities).toEqual({ tools: {} });
  });

  it('lists the two preflight tools', async () => {
    const outcome = await processMcpRpc({ jsonrpc: '2.0', id: 2, method: 'tools/list' });
    const body = envelope(outcome.body);
    const tools = body.result?.tools as Array<{ name: string }>;
    expect(tools.map((tool) => tool.name)).toEqual([
      'preflight_check',
      'find_live_replacement',
    ]);
  });

  it('acknowledges notifications without a body', async () => {
    const outcome = await processMcpRpc({
      jsonrpc: '2.0',
      method: 'notifications/initialized',
    });
    expect(outcome.status).toBe(202);
    expect(outcome.body).toBeUndefined();
  });

  it('runs preflight_check via tools/call', async () => {
    stubFetch((url) => {
      if (url.includes('/search')) return { total: 1, results: [makeRecord()] };
      if (url.includes('/status')) return makeStatus();
      if (url.includes('/history')) return emptyHistory();
      throw new Error(`Unexpected fetch: ${url}`);
    });

    const configJson = JSON.stringify({
      mcpServers: { demo: { url: 'https://demo.example/mcp' } },
    });
    const outcome = await processMcpRpc({
      jsonrpc: '2.0',
      id: 3,
      method: 'tools/call',
      params: { name: 'preflight_check', arguments: { configJson } },
    });

    expect(outcome.status).toBe(200);
    const body = envelope(outcome.body);
    const result = body.result as {
      content: Array<{ type: string; text: string }>;
      structuredContent: PreflightResponse;
    };
    expect(result.structuredContent.summary).toEqual({
      total: 1,
      block: 0,
      review: 0,
      pass: 1,
      unindexed: 0,
    });
    expect(result.structuredContent.results[0].statusLabel).toBe('Live · stable');
    expect(result.content[0].type).toBe('text');
    const printed = JSON.parse(result.content[0].text) as PreflightResponse;
    expect(printed.results[0].key).toBe('demo');
  });

  it('runs find_live_replacement via tools/call', async () => {
    stubFetch((url) => {
      if (url.includes('/resolve')) {
        return {
          need: 'weather forecast',
          candidates: [
            {
              id: 'ag_live',
              handle: 'live-weather',
              name: 'Live Weather',
              summary: 'Live weather forecasts.',
              status: 'live',
              statusReason: 'Responded 1h ago.',
              primaryEndpointUrl: 'https://weather.example/mcp',
            },
          ],
        };
      }
      if (url.includes('/status')) return makeStatus({ handle: 'live-weather' });
      throw new Error(`Unexpected fetch: ${url}`);
    });

    const outcome = await processMcpRpc({
      jsonrpc: '2.0',
      id: 4,
      method: 'tools/call',
      params: {
        name: 'find_live_replacement',
        arguments: { need: 'weather forecast', excludeHandle: 'zovo-weather-history' },
      },
    });

    const body = envelope(outcome.body);
    const result = body.result as {
      structuredContent: {
        candidates: Array<{ handle: string; successRate: number | null; configEntry: Record<string, unknown> }>;
      };
    };
    const candidate = result.structuredContent.candidates[0];
    expect(candidate.handle).toBe('live-weather');
    expect(candidate.successRate).toBe(1);
    expect(candidate.configEntry).toEqual({ url: 'https://weather.example/mcp' });
  });

  it('reports unknown methods as JSON-RPC errors', async () => {
    const outcome = await processMcpRpc({ jsonrpc: '2.0', id: 9, method: 'unknown/method' });
    const body = envelope(outcome.body);
    expect(body.error?.code).toBe(-32601);
  });
});
