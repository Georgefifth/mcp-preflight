import type { VercelRequest, VercelResponse } from '@vercel/node';
import { PreflightConfigError, runPreflight } from '../lib/preflight.js';

export interface ApiOutcome {
  status: number;
  body: unknown;
}

function applyCors(res: VercelResponse): void {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');
  res.setHeader('Cache-Control', 'no-store');
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function unwrapConfig(rawBody: unknown): unknown {
  if (typeof rawBody === 'string') {
    const trimmed = rawBody.trim();
    if (!trimmed) return rawBody;
    let parsed: unknown;
    try {
      parsed = JSON.parse(trimmed);
    } catch {
      return rawBody;
    }
    if (isPlainObject(parsed) && !('mcpServers' in parsed) && 'configJson' in parsed) {
      return parsed.configJson;
    }
    return rawBody;
  }
  if (isPlainObject(rawBody) && !('mcpServers' in rawBody) && 'configJson' in rawBody) {
    return rawBody.configJson;
  }
  return rawBody;
}

export async function processPreflight(rawBody: unknown): Promise<ApiOutcome> {
  try {
    const result = await runPreflight(unwrapConfig(rawBody));
    return { status: 200, body: result };
  } catch (error) {
    if (error instanceof PreflightConfigError) {
      return { status: 400, body: { error: error.message } };
    }
    const message = error instanceof Error ? error.message : 'Unknown error';
    return {
      status: 502,
      body: { error: `Wellknown lookup failed: ${message}` },
    };
  }
}

export default async function handler(
  req: VercelRequest,
  res: VercelResponse
): Promise<void> {
  applyCors(res);
  if (req.method === 'OPTIONS') {
    res.status(204).end();
    return;
  }
  if (req.method !== 'POST') {
    res.status(405).json({ error: 'Use POST with an mcp.json body.' });
    return;
  }

  const outcome = await processPreflight(req.body);
  res.status(outcome.status).json(outcome.body);
}
