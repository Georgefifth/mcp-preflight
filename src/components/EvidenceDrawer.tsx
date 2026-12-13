import { ExternalLink, ShieldAlert } from 'lucide-react';
import type { ServerAuditResult } from '../../lib/types';

interface Props {
  item: ServerAuditResult;
}

export function EvidenceDrawer({ item }: Props) {
  const ev = item.evidence;
  if (!ev) {
    return (
      <div className="drawer-panel">
        <p style={{ margin: 0, fontSize: '14px', color: 'var(--text-muted)' }}>
          {item.inputType === 'local'
            ? `Package "${item.target}" runs locally over stdio and is not listed in Wellknown's remote endpoint index. Verify the npm/PyPI package checksum and source repository before granting filesystem or shell permissions.`
            : `Endpoint "${item.target}" is not yet indexed in Wellknown. You can submit it at wellknown.network or search for an indexed alternative.`}
        </p>
      </div>
    );
  }

  return (
    <div className="drawer-panel">
      <div className="drawer-grid">
        <div className="fact-box">
          <div className="fact-label">30-day probe reliability</div>
          <div className="fact-val">
            {ev.probes > 0
              ? `${ev.okCount}/${ev.probes} checks (${Math.round((ev.successRate ?? 0) * 100)}%)`
              : '0 probes recorded'}
          </div>
        </div>
        <div className="fact-box">
          <div className="fact-label">Median response latency</div>
          <div className="fact-val">{ev.p50Ms !== null ? `${ev.p50Ms} ms` : 'Unavailable'}</div>
        </div>
        <div className="fact-box">
          <div className="fact-label">Tool-surface changes</div>
          <div className="fact-val">
            {ev.toolSurfaceChangeCount} change event{ev.toolSurfaceChangeCount === 1 ? '' : 's'}
            {ev.distinctSurfaces > 0 ? ` (${ev.distinctSurfaces} distinct surfaces)` : ''}
          </div>
        </div>
        <div className="fact-box">
          <div className="fact-label">Auth &amp; TLS ledger events</div>
          <div className="fact-val">
            {ev.authPostureChangeCount} auth · {ev.tlsChangeCount} TLS
          </div>
        </div>
      </div>

      {ev.hiddenTextCount > 0 && (
        <div className="error-banner" style={{ marginBottom: '12px' }}>
          <ShieldAlert size={18} />
          <span>
            Wellknown detected {ev.hiddenTextCount} hidden prompt text finding(s) in tool metadata (severity:{' '}
            {ev.hiddenTextLevel || 'flagged'}). Do not connect without manual audit.
          </span>
        </div>
      )}

      {ev.recentToolChanges.length > 0 ? (
        <div>
          <strong style={{ fontSize: '14px' }}>Recent tool-surface change events</strong>
          <ul className="diff-list">
            {ev.recentToolChanges.slice(0, 5).map((chg) => (
              <li key={chg.id} className="diff-item">
                <div className="diff-top">
                  <span>
                    <strong>{chg.at.slice(0, 10)}</strong>{' '}
                    {chg.beforeVersion || chg.afterVersion ? (
                      <span className="mono-chip">
                        v{chg.beforeVersion || '?'} → v{chg.afterVersion || '?'}
                      </span>
                    ) : null}
                    {chg.silentVersionBump && (
                      <span className="silent-tag">Changed without version bump</span>
                    )}
                  </span>
                  {chg.afterHash && (
                    <span className="mono-chip" title={`Full hash: ${chg.afterHash}`}>
                      sha {chg.afterHash.slice(0, 10)}
                    </span>
                  )}
                </div>
                <div>
                  {chg.changed.length > 0 && (
                    <span>
                      Changed:{' '}
                      {chg.changed.map((t) => (
                        <code key={t} className="mono-chip">
                          {t}
                        </code>
                      ))}
                    </span>
                  )}
                  {chg.added.length > 0 && (
                    <span>
                      Added:{' '}
                      {chg.added.map((t) => (
                        <code key={t} className="mono-chip">
                          {t}
                        </code>
                      ))}
                    </span>
                  )}
                  {chg.removed.length > 0 && (
                    <span>
                      Removed:{' '}
                      {chg.removed.map((t) => (
                        <code key={t} className="mono-chip">
                          {t}
                        </code>
                      ))}
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p style={{ margin: '4px 0 0', fontSize: '14px', color: 'var(--text-muted)' }}>
          {ev.basis === 'auth_boundary'
            ? 'Tool definitions are behind an OAuth/API-key boundary, so Wellknown verifies reachability and auth posture rather than tool schemas.'
            : 'No tool-surface change events recorded in the latest 100 ledger events.'}
        </p>
      )}

      <div
        style={{
          marginTop: '12px',
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          gap: '8px',
          fontSize: '13.5px',
        }}
      >
        <span style={{ color: 'var(--text-muted)' }}>
          Observed by Wellknown · Record <code className="mono-chip">{ev.handle}</code>
          {ev.lastObservedOkAt ? ` · Last OK ${ev.lastObservedOkAt.slice(0, 16).replace('T', ' ')} UTC` : ''}
        </span>
        <a href={ev.recordUrl} target="_blank" rel="noreferrer" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
          Observed by Wellknown — view full ledger <ExternalLink size={14} />
        </a>
      </div>
    </div>
  );
}
