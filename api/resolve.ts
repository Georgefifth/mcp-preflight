import type { VercelRequest, VercelResponse } from '@vercel/node';
import { resolveLiveAlternatives } from '../lib/wellknown.js';

export interface ApiOutcome {
  status: number;
  body: unknown;
}

interface ResolveInput {
  need: string;
  excludeHandle?: string;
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

function readInput(rawBody: unknown): ResolveInput | null {
  let payload: unknown = rawBody;
  if (typeof rawBody === 'string') {
    try {
      payload = JSON.parse(rawBody);
    } catch {
      return null;
    }
  }
  if (!isPlainObject(payload)) return null;
  const need = typeof payload.need === 'string' ? payload.need.trim() : '';
  if (!need) return null;
  const excludeHandle =
    typeof payload.excludeHandle === 'string' && payload.excludeHandle.trim().length > 0
      ? payload.excludeHandle.trim()
      : undefined;
  return { need, excludeHandle };
}

export async function processResolve(rawBody: unknown): Promise<ApiOutcome> {
  const input = readInput(rawBody);
  if (!input) {
    return {
      status: 400,
      body: {
        error:
          'Provide a JSON body with a non-empty "need" describing what the replacement should do.',
      },
    };
  }

  try {
    const result = await resolveLiveAlternatives(input.need, input.excludeHandle);
    return { status: 200, body: result };
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    return {
      status: 502,
      body: { error: `Wellknown resolve failed: ${message}` },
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
    res.status(405).json({ error: 'Use POST with a JSON body containing "need".' });
    return;
  }

  const outcome = await processResolve(req.body);
  res.status(outcome.status).json(outcome.body);
}
