import type {
  DailyProbeDay,
  McpServerConfigEntry,
  PreflightResponse,
  PreflightSummary,
  ServerAuditResult,
  ServerEvidence,
  ToolSurfaceChangeEvent,
  Verdict,
} from './types.js';
import {
  extractPackageName,
  fetchAgentStatusAndHistory,
  resolveRecordForEntry,
  toReliabilityBasis,
  WELLKNOWN_RECORD_BASE_URL,
  type WellknownEvent,
  type WellknownHistoryResponse,
  type WellknownSearchHit,
  type WellknownStatusResponse,
} from './wellknown.js';

export const MAX_SERVERS_PER_CHECK = 15;
const MAX_RECENT_TOOL_CHANGES = 10;

const SUGGESTED_NEEDS: Record<string, string> = {
  'weather-history': 'weather forecast',
  weather: 'weather forecast',
  firecrawl: 'web scraping search',
  crawl: 'web scraping search',
  context7: 'library documentation',
  docs: 'library documentation',
  github: 'github repository issues',
  notion: 'notion workspace docs',
  filesystem: 'local filesystem access',
  stripe: 'stripe payment links',
  slack: 'slack messages',
  postgres: 'postgres database queries',
  sqlite: 'sqlite database queries',
  memory: 'persistent memory storage',
  browser: 'browser automation',
  playwright: 'browser automation',
  fetch: 'fetch a web page',
  brave: 'web search',
  tavily: 'web search',
  search: 'web search',
  sequential: 'structured reasoning',
};

export type ParseMcpConfigResult =
  | { ok: true; servers: Record<string, McpServerConfigEntry> }
  | { ok: false; error: string };

export class PreflightConfigError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'PreflightConfigError';
  }
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function asString(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

function numberOr(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function stringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === 'string');
}

export function parseMcpConfig(raw: unknown): ParseMcpConfigResult {
  if (raw === undefined || raw === null) {
    return { ok: false, error: 'Paste an mcp.json config or load a sample first.' };
  }

  let parsed: unknown = raw;
  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    if (!trimmed) {
      return { ok: false, error: 'Paste an mcp.json config or load a sample first.' };
    }
    try {
      parsed = JSON.parse(trimmed);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unknown parse error';
      return { ok: false, error: `Invalid JSON: ${message}` };
    }
  }

  if (!isPlainObject(parsed)) {
    return {
      ok: false,
      error: 'Invalid mcp.json: expected an object with an "mcpServers" field.',
    };
  }

  const servers = parsed.mcpServers;
  if (servers === undefined) {
    return { ok: false, error: 'Missing "mcpServers" object.' };
  }
  if (!isPlainObject(servers)) {
    return {
      ok: false,
      error: '"mcpServers" must be an object mapping server names to entries.',
    };
  }

  const entries = Object.entries(servers);
  if (entries.length === 0) {
    return { ok: false, error: '"mcpServers" is empty. Add at least one server.' };
  }
  if (entries.length > MAX_SERVERS_PER_CHECK) {
    return {
      ok: false,
      error: `Too many servers (${entries.length}). Check up to ${MAX_SERVERS_PER_CHECK} per run.`,
    };
  }

  const validated: Record<string, McpServerConfigEntry> = {};
  for (const [key, value] of entries) {
    if (!isPlainObject(value)) {
      return {
        ok: false,
        error: `Server "${key}" must be an object with a "url" or "command" field.`,
      };
    }
    validated[key] = value as McpServerConfigEntry;
  }
  return { ok: true, servers: validated };
}

function firstSentence(summary: string): string {
  const trimmed = summary.trim();
  if (!trimmed) return '';
  const match = trimmed.match(/^[^.!?]*[.!?]/);
  return (match ? match[0] : trimmed).slice(0, 120).trim();
}

export function suggestedNeed(key: string, record: WellknownSearchHit | null): string {
  const normalized = key.trim().toLowerCase();
  const direct = SUGGESTED_NEEDS[normalized];
  if (direct) return direct;

  for (const [term, need] of Object.entries(SUGGESTED_NEEDS)) {
    if (term.length > 3 && normalized.includes(term)) return need;
  }

  const cleanedKey = normalized
    .replace(/[_-]+/g, ' ')
    .replace(/\b(mcp|server|client|api|proxy|official|the)\b/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

  const summary = typeof record?.summary === 'string' ? firstSentence(record.summary) : '';
  const combined = `${cleanedKey} ${summary}`.trim();
  return combined.slice(0, 120) || 'mcp server';
}

function toToolChange(event: WellknownEvent): ToolSurfaceChangeEvent {
  const before = event.before ?? {};
  const after = event.after ?? {};
  const beforeVersion = asString(before.serverVersion);
  const afterVersion = asString(after.serverVersion);
  return {
    id: asString(event.id) ?? '',
    at: asString(event.at) ?? '',
    beforeVersion,
    afterVersion,
    beforeHash: asString(before.hash),
    afterHash: asString(after.hash),
    added: stringArray(after.added),
    changed: stringArray(after.changed),
    removed: stringArray(after.removed),
    toolCount: numberOrNull(after.toolCount),
    silentVersionBump:
      beforeVersion !== null && afterVersion !== null && beforeVersion === afterVersion,
  };
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toISOString().slice(0, 10);
}

function formatPercent(successRate: number | null): string | null {
  if (successRate === null) return null;
  return `${Math.round(successRate * 1000) / 10}%`;
}

function buildEvidence(
  key: string,
  matchedBy: 'url' | 'package' | 'name',
  record: WellknownSearchHit,
  statusData: WellknownStatusResponse | null,
  historyData: WellknownHistoryResponse | null
): ServerEvidence {
  const reliability = statusData?.reliability;
  const surface = statusData?.toolSurface ?? null;
  const hiddenText = surface?.hiddenText ?? null;
  const events = historyData && Array.isArray(historyData.events) ? historyData.events : [];
  const toolChanges = events.filter((event) => event.kind === 'tool_surface_changed');
  const handle = asString(record.handle) ?? key;
  const endpoints = Array.isArray(statusData?.endpoints) ? statusData.endpoints : [];
  const primaryEndpoint = asString(record.primaryEndpointUrl);
  const firstEndpoint = endpoints.map((endpoint) => asString(endpoint.url)).find(Boolean) ?? null;

  const days: DailyProbeDay[] = Array.isArray(reliability?.days)
    ? reliability.days.map((day) => ({
        day: asString(day.day) ?? '',
        probes: numberOr(day.probes, 0),
        ok: numberOr(day.ok, 0),
        p50Ms: numberOrNull(day.p50Ms),
        p95Ms: numberOrNull(day.p95Ms),
      }))
    : [];

  const capabilities = Array.isArray(record.capabilities)
    ? record.capabilities
        .map((capability) => asString(capability?.slug))
        .filter((slug): slug is string => slug !== null)
    : [];

  return {
    handle,
    recordId: asString(record.id) ?? handle,
    name: asString(record.name) ?? key,
    recordUrl: `${WELLKNOWN_RECORD_BASE_URL}/${encodeURIComponent(handle)}`,
    matchedBy,
    endpointUrl: primaryEndpoint ?? firstEndpoint,
    status: asString(statusData?.status) ?? asString(record.status) ?? 'unknown',
    statusReason: asString(statusData?.statusReason) ?? asString(record.statusReason) ?? '',
    basis: toReliabilityBasis(reliability?.basis),
    probes: numberOr(reliability?.probes, 0),
    okCount: numberOr(reliability?.okCount, 0),
    successRate: numberOrNull(reliability?.successRate),
    p50Ms: numberOrNull(reliability?.p50Ms),
    days,
    toolCount: numberOrNull(surface?.toolCount),
    toolNames: stringArray(surface?.toolNames),
    distinctSurfaces: numberOr(surface?.distinctSurfaces, 0),
    hiddenTextLevel: asString(hiddenText?.level),
    hiddenTextCount: numberOr(hiddenText?.total, 0),
    toolSurfaceChangeCount: toolChanges.length,
    authPostureChangeCount: events.filter((event) => event.kind === 'auth_posture_changed').length,
    tlsChangeCount: events.filter((event) => event.kind === 'tls_changed').length,
    recentToolChanges: toolChanges.slice(0, MAX_RECENT_TOOL_CHANGES).map(toToolChange),
    lastObservedOkAt: asString(statusData?.lastOkAt) ?? asString(record.lastObservedOkAt),
    capabilities,
  };
}

export function classifyAuditResult(
  key: string,
  inputType: 'remote' | 'local',
  target: string,
  matchedBy: 'url' | 'package' | 'name',
  record: WellknownSearchHit | null,
  statusData: WellknownStatusResponse | null,
  historyData: WellknownHistoryResponse | null
): ServerAuditResult {
  if (!record) {
    const statusLabel = inputType === 'local' ? 'Not indexed (local package)' : 'Not indexed';
    const headlineReason =
      inputType === 'local'
        ? `No Wellknown record matches the local package "${target}". It runs on your machine, so there is no endpoint to probe — this is not evidence that it is broken.`
        : `No Wellknown record matches ${target}. The endpoint may be new, private, or simply not indexed yet.`;
    return {
      key,
      inputType,
      target,
      verdict: 'unindexed',
      statusLabel,
      headlineReason,
      suggestedNeed: suggestedNeed(key, null),
      evidence: null,
    };
  }

  const evidence = buildEvidence(key, matchedBy, record, statusData, historyData);
  const {
    status,
    basis,
    probes,
    okCount,
    successRate,
    p50Ms,
    hiddenTextCount,
    hiddenTextLevel,
    toolSurfaceChangeCount,
    authPostureChangeCount,
  } = evidence;
  const percent = formatPercent(successRate);

  let verdict: Verdict;
  let statusLabel: string;
  let headlineReason: string;

  if (status === 'unavailable' || (probes > 0 && successRate !== null && successRate < 0.5)) {
    verdict = 'block';
    statusLabel = 'Unreachable';
    const reason = evidence.statusReason || 'Wellknown could not reach this endpoint.';
    const probeLine =
      probes > 0
        ? ` Recent probes: ${okCount} of ${probes} succeeded${percent ? ` (${percent})` : ''}.`
        : '';
    headlineReason = `${reason}${probeLine}`;
  } else if (hiddenTextCount > 0) {
    verdict = 'block';
    statusLabel = 'Hidden text flagged';
    headlineReason = `Wellknown flagged ${hiddenTextCount} hidden-text ${
      hiddenTextCount === 1 ? 'finding' : 'findings'
    } in this server's tool surface${hiddenTextLevel ? ` (level: ${hiddenTextLevel})` : ''}. Review before connecting.`;
  } else if (status === 'unknown') {
    verdict = 'unindexed';
    statusLabel = inputType === 'local' ? 'Local package (unprobed)' : 'Status unknown';
    headlineReason =
      inputType === 'local'
        ? `Wellknown has a record for "${target}" but no successful probe for this local package. Unknown is not the same as dead.`
        : 'Wellknown has not completed a successful probe of this endpoint yet. Unknown is not the same as dead.';
  } else if (toolSurfaceChangeCount > 0) {
    verdict = 'review';
    statusLabel = basis === 'auth_boundary' ? 'Reachable · needs sign-in' : 'Live · surface drifted';
    const latest = evidence.recentToolChanges[0];
    const changedNames = latest ? [...latest.added, ...latest.changed, ...latest.removed] : [];
    const parts = [
      `Wellknown recorded ${toolSurfaceChangeCount} tool-surface ${
        toolSurfaceChangeCount === 1 ? 'change' : 'changes'
      }.`,
    ];
    if (latest) {
      const detail = changedNames.length
        ? ` changed ${changedNames.slice(0, 4).join(', ')}`
        : ' changed its tool surface';
      const versionNote = latest.silentVersionBump
        ? ` without a version bump (still ${latest.beforeVersion})`
        : '';
      parts.push(`The latest was ${formatDate(latest.at)} and${detail}${versionNote}.`);
    }
    headlineReason = parts.join(' ');
  } else if (basis === 'auth_boundary') {
    verdict = 'review';
    statusLabel = 'Reachable · needs sign-in';
    const authNote =
      authPostureChangeCount > 0
        ? ` ${authPostureChangeCount} auth-posture ${
            authPostureChangeCount === 1 ? 'change' : 'changes'
          } recorded.`
        : '';
    headlineReason = `${okCount} of ${probes} checks in the last 30 days reached the sign-in boundary (HTTP 401/403). The tools behind it are not observable without credentials.${authNote}`;
  } else if (successRate !== null && successRate < 0.95) {
    verdict = 'review';
    statusLabel = 'Degraded uptime';
    headlineReason = `${okCount} of ${probes} probes succeeded${
      percent ? ` (${percent})` : ''
    } in the last 30 days${p50Ms !== null ? `; p50 ${p50Ms} ms` : ''}.`;
  } else if (probes === 0 && successRate === null) {
    verdict = 'unindexed';
    statusLabel = inputType === 'local' ? 'Local package (unprobed)' : 'No probe data';
    headlineReason =
      'Wellknown has no completed probe for this endpoint in the last 30 days. Unknown is not the same as dead.';
  } else {
    verdict = 'pass';
    statusLabel = 'Live · stable';
    const toolNote =
      evidence.toolCount !== null
        ? ` ${evidence.toolCount} tools observed with no surface changes.`
        : '';
    headlineReason = `${okCount} of ${probes} probes succeeded${
      percent ? ` (${percent})` : ''
    } in the last 30 days${p50Ms !== null ? `; p50 ${p50Ms} ms` : ''}.${toolNote}`;
  }

  return {
    key,
    inputType,
    target,
    verdict,
    statusLabel,
    headlineReason,
    suggestedNeed: suggestedNeed(key, record),
    evidence,
  };
}

function fallbackTarget(key: string, entry: McpServerConfigEntry, inputType: 'remote' | 'local'): string {
  if (inputType === 'remote') {
    return asString(entry.url) ?? asString(entry.serverUrl) ?? key;
  }
  return extractPackageName(entry) ?? asString(entry.command) ?? key;
}

async function auditEntry(key: string, entry: McpServerConfigEntry): Promise<ServerAuditResult> {
  const inputType: 'remote' | 'local' =
    asString(entry.url) || asString(entry.serverUrl) ? 'remote' : 'local';

  try {
    const resolved = await resolveRecordForEntry(key, entry);
    if (!resolved) {
      return classifyAuditResult(
        key,
        inputType,
        fallbackTarget(key, entry, inputType),
        inputType === 'remote' ? 'url' : 'package',
        null,
        null,
        null
      );
    }

    let statusData: WellknownStatusResponse | null = null;
    let historyData: WellknownHistoryResponse | null = null;
    if (resolved.record) {
      const id = asString(resolved.record.id) ?? asString(resolved.record.handle);
      if (id) {
        const fetched = await fetchAgentStatusAndHistory(id);
        statusData = fetched.status;
        historyData = fetched.history;
      }
    }

    return classifyAuditResult(
      key,
      resolved.inputType,
      resolved.target,
      resolved.matchedBy,
      resolved.record,
      statusData,
      historyData
    );
  } catch (error) {
    const rawMessage = error instanceof Error ? error.message : 'Unknown error';
    const message = rawMessage.replace(/Bearer\s+\S+/gi, 'Bearer [redacted]').slice(0, 200);
    return {
      key,
      inputType,
      target: fallbackTarget(key, entry, inputType),
      verdict: 'unindexed',
      statusLabel: 'Lookup failed',
      headlineReason: `Wellknown lookup failed for this server: ${message}. This is a lookup problem, not a verdict on the server.`,
      suggestedNeed: suggestedNeed(key, null),
      evidence: null,
    };
  }
}

export async function runPreflight(rawConfig: unknown): Promise<PreflightResponse> {
  const parsed = parseMcpConfig(rawConfig);
  if (!parsed.ok) throw new PreflightConfigError(parsed.error);

  const entries = Object.entries(parsed.servers);
  const results = await Promise.all(entries.map(([key, entry]) => auditEntry(key, entry)));

  const summary: PreflightSummary = {
    total: results.length,
    block: 0,
    review: 0,
    pass: 0,
    unindexed: 0,
  };
  for (const result of results) summary[result.verdict] += 1;

  return {
    checkedAt: new Date().toISOString(),
    summary,
    results,
  };
}
