import type { DailyProbeDay } from '../../lib/types';

interface Props {
  days: DailyProbeDay[];
  probes: number;
  okCount: number;
  successRate: number | null;
  p50Ms: number | null;
}

export function ReliabilityStrip({ days, probes, okCount, successRate, p50Ms }: Props) {
  const recent = days.slice(-30);
  const pct = successRate !== null ? `${Math.round(successRate * 100)}%` : '—';

  if (probes === 0 && recent.length === 0) {
    return (
      <div className="reliability-cell" aria-label="No remote probes recorded">
        <span className="reliability-meta">No remote probes</span>
        <div className="strip-bars" aria-hidden="true">
          {Array.from({ length: 14 }).map((_, idx) => (
            <span key={idx} className="strip-bar empty" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="reliability-cell">
      <span className="reliability-meta">
        {pct} ({okCount}/{probes})
        {p50Ms !== null ? ` · ${p50Ms} ms` : ''}
      </span>
      <div className="strip-bars" title="Observed daily probes over the last 30 days">
        {recent.map((d) => {
          const cls =
            d.probes === 0
              ? 'empty'
              : d.ok === 0
                ? 'fail'
                : d.ok < d.probes
                  ? 'partial'
                  : 'ok';
          return (
            <span
              key={d.day}
              className={`strip-bar ${cls}`}
              title={`${d.day}: ${d.ok}/${d.probes} checks passed${d.p50Ms ? ` (${d.p50Ms} ms p50)` : ''}`}
            />
          );
        })}
      </div>
    </div>
  );
}
