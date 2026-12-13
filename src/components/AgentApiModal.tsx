import { useState } from 'react';
import { Check, Copy, X } from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
}

export function AgentApiModal({ open, onClose }: Props) {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  if (!open) return null;

  const origin = typeof window !== 'undefined' ? window.location.origin : 'https://mcp-preflight.vercel.app';
  const mcpSnippet = JSON.stringify(
    {
      mcpServers: {
        'mcp-preflight': {
          url: `${origin}/api/mcp`,
        },
      },
    },
    null,
    2
  );

  const curlSnippet = `curl -s -X POST "${origin}/api/mcp" \\
  -H "Content-Type: application/json" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`;

  async function copyText(id: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // Clipboard fallback ignored
    }
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="agent-modal-title">
      <div className="modal-card">
        <div className="modal-head">
          <h2 id="agent-modal-title">Connect an agent to MCP Preflight</h2>
          <button
            type="button"
            className="btn-row"
            onClick={onClose}
            aria-label="Close modal"
            style={{ minHeight: '40px', width: 'auto' }}
          >
            <X size={16} /> Close
          </button>
        </div>

        <p style={{ marginTop: 0, fontSize: '15px' }}>
          Agents can run the exact same Wellknown preflight audit before connecting to third-party servers by calling our
          Streamable HTTP MCP endpoint (<code className="mono-chip">preflight_check</code> and{' '}
          <code className="mono-chip">find_live_replacement</code>) or HTTP API (<code className="mono-chip">POST /api/preflight</code>).
        </p>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <strong style={{ fontSize: '14px' }}>1. Add to your agent&apos;s mcp.json</strong>
          <button
            type="button"
            className="btn-row"
            style={{ minHeight: '36px', width: 'auto' }}
            onClick={() => copyText('mcp', mcpSnippet)}
          >
            {copiedId === 'mcp' ? <Check size={14} /> : <Copy size={14} />}
            {copiedId === 'mcp' ? 'Copied' : 'Copy JSON'}
          </button>
        </div>
        <pre className="code-block">{mcpSnippet}</pre>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <strong style={{ fontSize: '14px' }}>2. Verify via curl</strong>
          <button
            type="button"
            className="btn-row"
            style={{ minHeight: '36px', width: 'auto' }}
            onClick={() => copyText('curl', curlSnippet)}
          >
            {copiedId === 'curl' ? <Check size={14} /> : <Copy size={14} />}
            {copiedId === 'curl' ? 'Copied' : 'Copy command'}
          </button>
        </div>
        <pre className="code-block">{curlSnippet}</pre>
      </div>
    </div>
  );
}
