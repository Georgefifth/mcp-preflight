export type Verdict = 'block' | 'review' | 'pass' | 'unindexed';

export type ReliabilityBasis = 'service' | 'auth_boundary' | 'none' | 'unknown';

export interface DailyProbeDay {
  day: string;
  probes: number;
  ok: number;
  p50Ms: number | null;
  p95Ms: number | null;
}

export interface ToolSurfaceChangeEvent {
  id: string;
  at: string;
  beforeVersion: string | null;
  afterVersion: string | null;
  beforeHash: string | null;
  afterHash: string | null;
  added: string[];
  changed: string[];
  removed: string[];
  toolCount: number | null;
  silentVersionBump: boolean;
}

export interface ServerEvidence {
  handle: string;
  recordId: string;
  name: string;
  recordUrl: string;
  matchedBy: 'url' | 'package' | 'name';
  endpointUrl: string | null;
  status: string;
  statusReason: string;
  basis: ReliabilityBasis;
  probes: number;
  okCount: number;
  successRate: number | null;
  p50Ms: number | null;
  days: DailyProbeDay[];
  toolCount: number | null;
  toolNames: string[];
  distinctSurfaces: number;
  hiddenTextLevel: string | null;
  hiddenTextCount: number;
  toolSurfaceChangeCount: number;
  authPostureChangeCount: number;
  tlsChangeCount: number;
  recentToolChanges: ToolSurfaceChangeEvent[];
  lastObservedOkAt: string | null;
  capabilities: string[];
}

export interface ServerAuditResult {
  key: string;
  inputType: 'remote' | 'local';
  target: string;
  verdict: Verdict;
  statusLabel: string;
  headlineReason: string;
  suggestedNeed: string;
  evidence: ServerEvidence | null;
}

export interface PreflightSummary {
  total: number;
  block: number;
  review: number;
  pass: number;
  unindexed: number;
}

export interface PreflightResponse {
  checkedAt: string;
  summary: PreflightSummary;
  results: ServerAuditResult[];
}

export interface ReplacementCandidate {
  id: string;
  handle: string;
  name: string;
  summary: string;
  endpointUrl: string | null;
  status: string;
  statusReason: string;
  basis: ReliabilityBasis;
  successRate: number | null;
  probes: number;
  okCount: number;
  p50Ms: number | null;
  recordUrl: string;
  configEntry: Record<string, unknown>;
}

export interface ResolveResponse {
  need: string;
  candidates: ReplacementCandidate[];
}

export interface McpServerConfigEntry {
  url?: string;
  serverUrl?: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  headers?: Record<string, string>;
  type?: string;
  [k: string]: unknown;
}

export interface McpConfigFile {
  mcpServers: Record<string, McpServerConfigEntry>;
}
