import type {
  McpServerConfigEntry,
  ReliabilityBasis,
  ReplacementCandidate,
  ResolveResponse,
} from './types.js';

export const WELLKNOWN_BASE_URL = 'https://wellknown.network/api/v1';
export const WELLKNOWN_TIMEOUT_MS = 8_000;
export const WELLKNOWN_CACHE_TTL_MS = 60_000;
export const WELLKNOWN_RECORD_BASE_URL = 'https://wellknown.network/agents';

const MAX_CACHE_ENTRIES = 250;
const USER_AGENT = 'mcp-preflight/1.0';

export interface WellknownPackageFacts {
  name?: string | null;
  registry?: string | null;
  latestVersion?: string | null;
  [key: string]: unknown;
}

export interface WellknownCapability {
  slug?: string | null;
  name?: string | null;
  confidence?: number | null;
  [key: string]: unknown;
}

export interface WellknownSearchHit {
  id?: string;
  handle?: string;
  name?: string | null;
  summary?: string | null;
  status?: string | null;
  statusReason?: string | null;
  lastObservedOkAt?: string | null;
  primaryEndpointUrl?: string | null;
  packageFacts?: WellknownPackageFacts | null;
  capabilities?: WellknownCapability[];
  [key: string]: unknown;
}

export interface WellknownSearchResponse {
  results?: WellknownSearchHit[];
  total?: number;
  [key: string]: unknown;
}

export interface WellknownSurfaceSnapshot {
  hash?: string | null;
  toolCount?: number | null;
  serverVersion?: string | null;
  added?: string[];
  changed?: string[];
  removed?: string[];
  [key: string]: unknown;
}

export interface WellknownEvent {
  id?: string;
  kind?: string;
  at?: string;
  endpointId?: string | null;
  before?: WellknownSurfaceSnapshot | null;
  after?: WellknownSurfaceSnapshot | null;
  [key: string]: unknown;
}

export interface WellknownDay {
  day?: string;
  probes?: number;
  ok?: number;
  p50Ms?: number | null;
  p95Ms?: number | null;
  [key: string]: unknown;
}

export interface WellknownReliability {
  windowDays?: number;
  probes?: number;
  okCount?: number;
  successRate?: number | null;
  p50Ms?: number | null;
  basis?: string;
  days?: WellknownDay[];
  authBoundaryOk?: number;
  serviceOk?: number;
  [key: string]: unknown;
}

export interface WellknownHiddenText {
  level?: string | null;
  total?: number;
  tools?: number;
  kinds?: string[];
  findings?: unknown[];
  [key: string]: unknown;
}

export interface WellknownToolSurface {
  toolCount?: number | null;
  toolNames?: string[];
  distinctSurfaces?: number;
  serverVersion?: string | null;
  hiddenText?: WellknownHiddenText | null;
  [key: string]: unknown;
}

export interface WellknownEndpoint {
  url?: string | null;
  type?: string | null;
  [key: string]: unknown;
}

export interface WellknownStatusResponse {
  id?: string;
  handle?: string;
  status?: string;
  statusReason?: string | null;
  lastOkAt?: string | null;
  lastProbedAt?: string | null;
  reliability?: WellknownReliability;
  toolSurface?: WellknownToolSurface | null;
  endpoints?: WellknownEndpoint[];
  recentEvents?: WellknownEvent[];
  [key: string]: unknown;
}

export interface WellknownHistoryResponse {
  id?: string;
  handle?: string;
  count?: number;
  events?: WellknownEvent[];
  [key: string]: unknown;
}

export interface WellknownResolveResponse {
  need?: string;
  candidates?: WellknownSearchHit[];
  recommendation?: {
    agent?: string;
    id?: string;
    endpoint?: string | null;
    confidence?: string;
    basis?: string;
  } | null;
  relaxedConstraints?: string[];
  [key: string]: unknown;
}

export interface ResolvedRecord {
  inputType: 'remote' | 'local';
  target: string;
  matchedBy: 'url' | 'package' | 'name';
  record: WellknownSearchHit | null;
}

export interface AgentStatusAndHistory {
  status: WellknownStatusResponse | null;
  history: WellknownHistoryResponse | null;
}

interface CacheEntry {
  expiresAt: number;
  value: unknown;
}

const cache = new Map<string, CacheEntry>();

export function clearWellknownCache(): void {
  cache.clear();
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function asString(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

export function toReliabilityBasis(value: unknown): ReliabilityBasis {
  return value === 'service' || value === 'auth_boundary' || value === 'none' || value === 'unknown'
    ? value
    : 'unknown';
}

export function normalizeEndpointUrl(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
    parsed.hash = '';
    const path = parsed.pathname.replace(/\/+$/, '');
    return `${parsed.protocol}//${parsed.host}${path}${parsed.search}`;
  } catch {
    return null;
  }
}

function hostnameOf(raw: string): string | null {
  try {
    const parsed = new URL(raw.trim());
    return parsed.hostname.toLowerCase() || null;
  } catch {
    return null;
  }
}

function normalizePackageSpec(spec: string): string {
  const cleaned = spec.trim();
  if (!cleaned || cleaned.startsWith('-')) return '';
  if (cleaned.startsWith('@')) {
    const slash = cleaned.indexOf('/');
    if (slash === -1) return cleaned;
    const versionAt = cleaned.indexOf('@', slash);
    return versionAt === -1 ? cleaned : cleaned.slice(0, versionAt);
  }
  const versionAt = cleaned.indexOf('@');
  return versionAt === -1 ? cleaned : cleaned.slice(0, versionAt);
}

export function extractPackageName(entry: McpServerConfigEntry): string | null {
  if (typeof entry.command !== 'string' || entry.command.length === 0) return null;
  const args = Array.isArray(entry.args) ? entry.args : [];
  for (const arg of args) {
    if (typeof arg !== 'string') continue;
    const value = arg.trim();
    if (!value || value.startsWith('-')) continue;
    if (value.startsWith('/') || value.startsWith('./') || value.startsWith('../') || value.startsWith('~')) {
      continue;
    }
    const packageName = normalizePackageSpec(value);
    if (packageName) return packageName;
  }
  return null;
}

function buildHeaders(hasBody: boolean): Record<string, string> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'User-Agent': USER_AGENT,
  };
  if (hasBody) headers['Content-Type'] = 'application/json';
  const apiKey = process.env.WELLKNOWN_API_KEY;
  if (apiKey) headers.Authorization = `Bearer ${apiKey}`;
  return headers;
}

async function wellknownFetch<T>(path: string, body?: unknown): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), WELLKNOWN_TIMEOUT_MS);
  try {
    const response = await fetch(`${WELLKNOWN_BASE_URL}${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: buildHeaders(body !== undefined),
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    if (!response.ok) {
      const detail = (await response.text().catch(() => '')).slice(0, 200);
      throw new Error(
        `Wellknown request failed (${response.status})${detail ? `: ${detail}` : ''}`
      );
    }
    return (await response.json()) as T;
  } finally {
    clearTimeout(timeout);
  }
}

async function cachedGet<T>(path: string): Promise<T> {
  const hit = cache.get(path);
  if (hit && hit.expiresAt > Date.now()) return hit.value as T;
  const value = await wellknownFetch<T>(path);
  if (cache.size >= MAX_CACHE_ENTRIES) {
    const oldest = cache.keys().next().value;
    if (oldest !== undefined) cache.delete(oldest);
  }
  cache.set(path, { expiresAt: Date.now() + WELLKNOWN_CACHE_TTL_MS, value });
  return value;
}

async function search(query: string): Promise<WellknownSearchHit[]> {
  const response = await cachedGet<WellknownSearchResponse>(`/search?${query}`);
  return Array.isArray(response.results) ? response.results : [];
}

function endpointContains(result: WellknownSearchHit, needle: string): boolean {
  const endpoint = asString(result.primaryEndpointUrl);
  return endpoint !== null && endpoint.toLowerCase().includes(needle.toLowerCase());
}

async function resolveRemote(entry: McpServerConfigEntry): Promise<ResolvedRecord | null> {
  const rawTarget = asString(entry.url) ?? asString(entry.serverUrl);
  if (!rawTarget) return null;
  const normalized = normalizeEndpointUrl(rawTarget);
  const hostname = hostnameOf(rawTarget);
  if (!normalized || !hostname) return null;

  const hostResults = await search(
    `q=${encodeURIComponent(hostname)}&protocol=mcp&limit=10`
  );
  const exact = hostResults.find(
    (result) => normalizeEndpointUrl(asString(result.primaryEndpointUrl) ?? '') === normalized
  );
  const sameHost = exact ?? hostResults.find(
    (result) => hostnameOf(asString(result.primaryEndpointUrl) ?? '') === hostname
  );
  if (sameHost) {
    return { inputType: 'remote', target: normalized, matchedBy: 'url', record: sameHost };
  }

  return null;
}

async function resolveRemoteByName(
  key: string,
  entry: McpServerConfigEntry
): Promise<ResolvedRecord | null> {
  const rawTarget = asString(entry.url) ?? asString(entry.serverUrl);
  if (!rawTarget) return null;
  const normalized = normalizeEndpointUrl(rawTarget);
  const hostname = hostnameOf(rawTarget);
  if (!normalized || !hostname) return null;

  const nameResults = await search(
    `q=${encodeURIComponent(key)}&remote=true&limit=10`
  );
  const confirmed = nameResults.find((result) => endpointContains(result, hostname));
  if (confirmed) {
    return { inputType: 'remote', target: normalized, matchedBy: 'name', record: confirmed };
  }

  // Dead endpoints rank poorly in a normal search; ask for unavailable records
  // explicitly, but still require the exact target hostname on the endpoint.
  const downResults = await search(
    `q=${encodeURIComponent(key)}&remote=true&status=unavailable&limit=10`
  );
  const confirmedDown = downResults.find((result) => endpointContains(result, hostname));
  if (!confirmedDown) return null;
  return { inputType: 'remote', target: normalized, matchedBy: 'name', record: confirmedDown };
}

async function resolveLocal(entry: McpServerConfigEntry): Promise<ResolvedRecord | null> {
  const packageName = extractPackageName(entry);
  if (!packageName) return null;

  const results = await search(`q=${encodeURIComponent(packageName)}&limit=8`);
  const matched = results.find((result) => {
    const endpoint = asString(result.primaryEndpointUrl);
    if (endpoint === `npm:${packageName}` || endpoint === `pypi:${packageName}`) return true;
    const factsName = isPlainObject(result.packageFacts)
      ? asString(result.packageFacts.name)
      : null;
    return factsName === packageName;
  });

  return {
    inputType: 'local',
    target: packageName,
    matchedBy: 'package',
    record: matched ?? null,
  };
}

export async function resolveRecordForEntry(
  key: string,
  entry: McpServerConfigEntry
): Promise<ResolvedRecord | null> {
  if (asString(entry.url) || asString(entry.serverUrl)) {
    const direct = await resolveRemote(entry);
    if (direct) return direct;
    return resolveRemoteByName(key, entry);
  }
  if (typeof entry.command === 'string') return resolveLocal(entry);
  return null;
}

export async function fetchAgentStatus(handleOrId: string): Promise<WellknownStatusResponse | null> {
  try {
    return await cachedGet<WellknownStatusResponse>(
      `/agents/${encodeURIComponent(handleOrId)}/status?limit=30`
    );
  } catch {
    return null;
  }
}

export async function fetchAgentHistory(handleOrId: string): Promise<WellknownHistoryResponse | null> {
  try {
    return await cachedGet<WellknownHistoryResponse>(
      `/agents/${encodeURIComponent(handleOrId)}/history?limit=100`
    );
  } catch {
    return null;
  }
}

export async function fetchAgentStatusAndHistory(
  handleOrId: string
): Promise<AgentStatusAndHistory> {
  const [status, history] = await Promise.all([
    fetchAgentStatus(handleOrId),
    fetchAgentHistory(handleOrId),
  ]);
  return { status, history };
}

function configEntryFor(endpointUrl: string | null): Record<string, unknown> {
  if (!endpointUrl) return {};
  if (endpointUrl.startsWith('npm:')) {
    return { command: 'npx', args: ['-y', endpointUrl.slice('npm:'.length)] };
  }
  if (endpointUrl.startsWith('pypi:')) {
    return { command: 'uvx', args: [endpointUrl.slice('pypi:'.length)] };
  }
  return { url: endpointUrl };
}

function stringOr(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.length > 0 ? value : fallback;
}

function numberOr(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export async function resolveLiveAlternatives(
  need: string,
  excludeHandle?: string
): Promise<ResolveResponse> {
  const trimmedNeed = need.trim();
  if (!trimmedNeed) {
    throw new Error('A short "need" is required to find a live replacement.');
  }

  const response = await wellknownFetch<WellknownResolveResponse>('/resolve', {
    need: trimmedNeed,
    protocols: ['mcp'],
    requireLive: true,
    limit: 5,
  });

  const excluded = excludeHandle?.trim().toLowerCase();
  const rawCandidates = Array.isArray(response.candidates) ? response.candidates : [];
  const filtered = rawCandidates.filter((candidate) => {
    const handle = asString(candidate.handle);
    if (!handle) return false;
    if (excluded && handle.toLowerCase() === excluded) return false;
    return asString(candidate.primaryEndpointUrl) !== null;
  });

  const candidates = await Promise.all(
    filtered.slice(0, 5).map(async (candidate, index) => {
      const handle = stringOr(candidate.handle, '');
      const statusData = index < 3 ? await fetchAgentStatus(handle) : null;
      const reliability = statusData?.reliability;
      const endpointUrl = asString(candidate.primaryEndpointUrl);

      const enriched: ReplacementCandidate = {
        id: stringOr(candidate.id, handle),
        handle,
        name: stringOr(candidate.name, handle),
        summary: typeof candidate.summary === 'string' ? candidate.summary : '',
        endpointUrl,
        status: stringOr(statusData?.status, stringOr(candidate.status, 'unknown')),
        statusReason: stringOr(
          statusData?.statusReason,
          stringOr(candidate.statusReason, '')
        ),
        basis: toReliabilityBasis(reliability?.basis),
        successRate: numberOrNull(reliability?.successRate),
        probes: numberOr(reliability?.probes, 0),
        okCount: numberOr(reliability?.okCount, 0),
        p50Ms: numberOrNull(reliability?.p50Ms),
        recordUrl: `${WELLKNOWN_RECORD_BASE_URL}/${encodeURIComponent(handle)}`,
        configEntry: configEntryFor(endpointUrl),
      };
      return enriched;
    })
  );

  return { need: trimmedNeed, candidates };
}
