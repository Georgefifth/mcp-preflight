import { useEffect, useState } from 'react';
import { ArrowRightLeft, ExternalLink, Search } from 'lucide-react';
import type { ReplacementCandidate, ResolveResponse, ServerAuditResult } from '../../lib/types';

interface Props {
  item: ServerAuditResult;
  onSwap: (serverKey: string, candidate: ReplacementCandidate) => void;
}

export function ReplacementDrawer({ item, onSwap }: Props) {
  const [need, setNeed] = useState(item.suggestedNeed || item.key);
  const [loading, setLoading] = useState(false);
  const [loadedOnce, setLoadedOnce] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<ReplacementCandidate[]>([]);

  async function searchAlternatives(query: string) {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch('/api/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          need: query,
          excludeHandle: item.evidence?.handle,
        }),
      });
      const data = (await resp.json()) as ResolveResponse & { error?: string };
      if (!resp.ok) {
        throw new Error(data.error || 'Could not query Wellknown live alternatives.');
      }
      setCandidates(data.candidates || []);
      setLoadedOnce(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch live alternatives.');
      setLoadedOnce(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void searchAlternatives(item.suggestedNeed || item.key);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item.key]);

  return (
    <div className="drawer-panel">
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center' }}>
        <label htmlFor={`need-${item.key}`} style={{ fontSize: '14px', fontWeight: 700 }}>
          Capability query:
        </label>
        <input
          id={`need-${item.key}`}
          type="text"
          value={need}
          onChange={(e) => setNeed(e.target.value)}
          style={{
            flex: '1 1 220px',
            minHeight: '40px',
            padding: '6px 10px',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-sm)',
            background: 'var(--bg-surface)',
            fontSize: '14px',
          }}
        />
        <button
          type="button"
          className="btn-row primary-fix"
          onClick={() => searchAlternatives(need)}
          disabled={loading}
        >
          <Search size={15} />
          {loading ? 'Searching live index…' : loadedOnce ? 'Search again' : 'Load live alternatives'}
        </button>
      </div>

      {error && (
        <div className="error-banner">
          <span>{error}</span>
        </div>
      )}

      {!loadedOnce && !loading && (
        <p style={{ margin: '10px 0 0', fontSize: '14px', color: 'var(--text-muted)' }}>
          Queries Wellknown <code className="mono-chip">POST /resolve</code> with{' '}
          <code className="mono-chip">requireLive: true</code> to find verified replacements for{' '}
          <strong>{item.key}</strong>.
        </p>
      )}

      {loadedOnce && !loading && candidates.length === 0 && !error && (
        <p style={{ margin: '10px 0 0', fontSize: '14px', color: 'var(--text-muted)' }}>
          No live replacement matched "{need}" automatically — try broadening the capability phrase above.
        </p>
      )}

      {candidates.length > 0 && (
        <div className="candidate-list">
          {candidates.map((cand) => (
            <div key={cand.id} className="candidate-card">
              <div className="candidate-info">
                <div className="candidate-title">
                  {cand.name}{' '}
                  <a
                    href={cand.recordUrl}
                    target="_blank"
                    rel="noreferrer"
                    style={{ fontSize: '13px', fontWeight: 500, marginLeft: '6px' }}
                  >
                    {cand.handle} <ExternalLink size={12} style={{ verticalAlign: 'middle' }} />
                  </a>
                </div>
                <div className="candidate-meta">
                  {cand.status === 'live' ? 'Live' : cand.status}
                  {cand.basis === 'auth_boundary' ? ' (needs sign-in)' : ''}
                  {cand.probes > 0 && cand.successRate !== null
                    ? ` · ${Math.round(cand.successRate * 100)}% (${cand.okCount}/${cand.probes} probes)`
                    : ''}
                  {cand.p50Ms !== null ? ` · ${cand.p50Ms} ms p50` : ''}
                  {cand.endpointUrl ? ` · ${cand.endpointUrl}` : ''}
                </div>
                {cand.summary && (
                  <div style={{ fontSize: '13.5px', marginTop: '4px', color: 'var(--text-primary)' }}>
                    {cand.summary}
                  </div>
                )}
              </div>
              <button
                type="button"
                className="btn-row primary-fix"
                onClick={() => onSwap(item.key, cand)}
              >
                <ArrowRightLeft size={15} />
                Swap into config
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
