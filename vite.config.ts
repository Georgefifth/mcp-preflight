import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import type { IncomingMessage } from 'node:http';
import { processPreflight } from './api/preflight';
import { processResolve } from './api/resolve';
import { processMcpRpc } from './api/mcp';

type ApiProcessor = (rawBody: unknown) => Promise<{ status: number; body?: unknown }>;

const ROUTES: Record<string, ApiProcessor> = {
  '/api/preflight': processPreflight,
  '/api/resolve': processResolve,
  '/api/mcp': processMcpRpc,
};

const MAX_BODY_BYTES = 1_000_000;

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    const chunks: Uint8Array[] = [];
    let size = 0;
    req.on('data', (chunk: Buffer) => {
      size += chunk.length;
      if (size > MAX_BODY_BYTES) {
        reject(new Error('Request body is too large (1 MB limit).'));
        req.destroy();
        return;
      }
      chunks.push(new Uint8Array(chunk));
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

function apiMiddleware(): Plugin {
  return {
    name: 'mcp-preflight-api',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = (req.url ?? '').split('?')[0];
        const processor = ROUTES[path];
        if (!processor) {
          next();
          return;
        }

        res.setHeader('Access-Control-Allow-Origin', '*');
        res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
        res.setHeader(
          'Access-Control-Allow-Headers',
          'Content-Type, Authorization, Mcp-Session-Id, MCP-Protocol-Version'
        );
        res.setHeader('Cache-Control', 'no-store');

        if (req.method === 'OPTIONS') {
          res.statusCode = 204;
          res.end();
          return;
        }
        if (req.method !== 'POST') {
          res.statusCode = 405;
          res.setHeader('Content-Type', 'application/json; charset=utf-8');
          res.end(JSON.stringify({ error: 'Use POST.' }));
          return;
        }

        void (async () => {
          let raw: string;
          try {
            raw = await readBody(req);
          } catch (error) {
            res.statusCode = 413;
            res.setHeader('Content-Type', 'application/json; charset=utf-8');
            res.end(
              JSON.stringify({
                error: error instanceof Error ? error.message : 'Could not read the request body.',
              })
            );
            return;
          }

          const outcome = await processor(raw);
          res.statusCode = outcome.status;
          if (outcome.body === undefined) {
            res.end();
            return;
          }
          res.setHeader('Content-Type', 'application/json; charset=utf-8');
          res.end(JSON.stringify(outcome.body));
        })().catch((error: unknown) => {
          if (res.headersSent) return;
          res.statusCode = 500;
          res.setHeader('Content-Type', 'application/json; charset=utf-8');
          res.end(
            JSON.stringify({
              error: error instanceof Error ? error.message : 'Internal error',
            })
          );
        });
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), apiMiddleware()],
});
