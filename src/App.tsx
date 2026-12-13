import { useRef, useState } from 'react';
import {
  AlertTriangle,
  ArrowRightLeft,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  FileCode2,
  HelpCircle,
  Play,
  ShieldCheck,
  Terminal,
  XCircle,
} from 'lucide-react';
import { SAMPLE_PRESETS } from '../lib/sample-configs';
import type {
  McpConfigFile,
  PreflightResponse,
  ReplacementCandidate,
  ServerAuditResult,
  Verdict,
} from '../lib/types';
import { AgentApiModal } from './components/AgentApiModal';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { ReplacementDrawer } from './components/ReplacementDrawer';
import { ReliabilityStrip } from './components/ReliabilityStrip';

type VerdictFilter = 'all' | Verdict;

function VerdictIcon({ verdict }: { verdict: Verdict }) {
  if (verdict === 'block') return <XCircle size={14} />;
  if (verdict === 'review') return <AlertTriangle size={14} />;
  if (verdict === 'pass') return <CheckCircle2 size={14} />;
  return <HelpCircle size={14} />;
}

function verdictLabel(v: Verdict): string {
  if (v === 'block') return 'Block';
  if (v === 'review') return 'Review';
  if (v === 'pass') return 'Pass';
  return 'Not indexed';
}

export default function App() {
  const [selectedPreset, setSelectedPreset] = useState<string>(SAMPLE_PRESETS[0].id);
  const [configText, setConfigText] = useState<string>(SAMPLE_PRESETS[0].configJson);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<PreflightResponse | null>(null);
  const [filter, setFilter] = useState<VerdictFilter>('all');
  const [expandedEvidence, setExpandedEvidence] = useState<Record<string, boolean>>({});
  const [expandedReplace, setExpandedReplace] = useState<Record<string, boolean>>({});
  const [swapBanner, setSwapBanner] = useState<string | null>(null);
  const [copiedClean, setCopiedClean] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  function loadPreset(presetId: string) {
    const preset = SAMPLE_PRESETS.find((p) => p.id === presetId);
    if (!preset) return;
    setSelectedPreset(preset.id);
    setConfigText(preset.configJson);
    setError(null);
    setSwapBanner(null);
  }

  async function runAudit(overrideText?: string, keepSwapBanner = false) {
    const raw = (overrideText ?? configText).trim();
    if (!raw) {
      setError('Paste an mcp.json object with "mcpServers", or load a sample preset above.');
      textareaRef.current?.focus();
      return;
    }

    try {
      const parsed = JSON.parse(raw) as unknown;
      if (!parsed || typeof parsed !== 'object' || !('mcpServers' in parsed)) {
        setError('Missing "mcpServers" object. Expected { "mcpServers": { ... } }.');
        textareaRef.current?.focus();
        return;
      }
    } catch (e) {
      setError(`Invalid JSON: ${e instanceof Error ? e.message : 'check commas and quotes'}.`);
      textareaRef.current?.focus();
      return;
    }

    setLoading(true);
    setError(null);
    if (!keepSwapBanner) setSwapBanner(null);
    try {
      const resp = await fetch('/api/preflight', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ configJson: raw }),
      });
      const json = (await resp.json()) as PreflightResponse & { error?: string };
      if (!resp.ok) {
        throw new Error(json.error || 'Preflight request failed.');
      }
      setData(json);
      setFilter('all');
      setExpandedEvidence({});
      setExpandedReplace({});
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Unable to reach preflight service. Please retry.');
    } finally {
      setLoading(false);
    }
  }

  function handleSwap(serverKey: string, candidate: ReplacementCandidate) {
    try {
      const parsed = JSON.parse(configText) as McpConfigFile;
      if (!parsed.mcpServers) return;
      const newKey = candidate.handle.replace(/[^a-zA-Z0-9_-]/g, '-');
      const nextServers: Record<string, typeof parsed.mcpServers[string]> = {};
      for (const [k, v] of Object.entries(parsed.mcpServers)) {
        if (k === serverKey) {
          nextServers[newKey] = candidate.configEntry as typeof v;
        } else {
          nextServers[k] = v;
        }
      }
      const nextJson = JSON.stringify({ ...parsed, mcpServers: nextServers }, null, 2);
      setConfigText(nextJson);
      setSelectedPreset('custom');
      setSwapBanner(`Replaced "${serverKey}" with live Wellknown server "${candidate.name}" (${newKey}).`);
      void runAudit(nextJson, true);
    } catch {
      setError('Could not update config JSON during swap.');
    }
  }

  async function copyCleanedConfig() {
    try {
      await navigator.clipboard.writeText(configText);
      setCopiedClean(true);
      setTimeout(() => setCopiedClean(false), 2000);
    } catch {
      setError('Clipboard copy was blocked by browser permissions; copy directly from the editor.');
    }
  }

  function downloadCleanedConfig() {
    const blob = new Blob([configText], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'mcp.preflight-cleaned.json';
    a.click();
    URL.revokeObjectURL(url);
  }

  function toggleEvidence(key: string) {
    setExpandedEvidence((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function toggleReplace(key: string) {
    setExpandedReplace((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  const visibleResults: ServerAuditResult[] = data
    ? data.results.filter((r) => filter === 'all' || r.verdict === filter)
    : [];

  return (
    <div className="page-shell">
      <header className="masthead">
        <div>
          <div className="masthead-title-row">
            <h1>MCP Preflight</h1>
            <span className="provenance-tag">
              <ShieldCheck size={14} />
              Observed by Wellknown
            </span>
          </div>
          <p className="masthead-sub">
            Audit every server&apos;s live uptime, tool-surface drift, and auth posture before your agent connects.
          </p>
        </div>

        <button type="button" className="btn-outline" onClick={() => setModalOpen(true)}>
          <Terminal size={16} />
          Connect an agent (MCP)
        </button>
      </header>

      <section className="input-panel" aria-label="MCP configuration input">
        <div className="input-top-bar">
          <label htmlFor="mcp-config-input" className="input-label">
            <FileCode2 size={17} />
            Paste mcp.json configuration
          </label>
          <div className="preset-group" role="group" aria-label="Sample presets">
            {SAMPLE_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className={`preset-btn ${selectedPreset === preset.id ? 'active' : ''}`}
                onClick={() => loadPreset(preset.id)}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <textarea
          id="mcp-config-input"
          ref={textareaRef}
          className="config-textarea"
          value={configText}
          onChange={(e) => {
            setConfigText(e.target.value);
            setSelectedPreset('custom');
          }}
          spellCheck={false}
          placeholder='{"mcpServers": { "firecrawl": { "url": "https://mcp.firecrawl.dev/v2/mcp" } }}'
        />

        <div className="input-actions">
          <span className="input-hint">
            Stateless check · zero login · up to 15 servers per batch
          </span>
          <div className="input-action-buttons">
            <button
              type="button"
              className="btn-outline"
              onClick={() => {
                setConfigText('');
                setSelectedPreset('custom');
                setError(null);
                textareaRef.current?.focus();
              }}
            >
              Clear
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void runAudit()}
              disabled={loading}
            >
              <Play size={16} />
              {loading ? 'Checking Wellknown index…' : 'Run preflight check'}
            </button>
          </div>
        </div>

        {error && (
          <div className="error-banner" role="alert">
            <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        {swapBanner && (
          <div className="swap-notice" role="status">
            <span>{swapBanner}</span>
            <button type="button" className="btn-row" onClick={() => void copyCleanedConfig()}>
              {copiedClean ? <Check size={14} /> : <Copy size={14} />}
              {copiedClean ? 'Copied cleaned JSON' : 'Copy cleaned mcp.json'}
            </button>
          </div>
        )}
      </section>

      {data && (
        <section className="results-section" aria-label="Preflight audit results">
          <div className="summary-header">
            <div className="verdict-tabs" role="tablist" aria-label="Filter servers by verdict">
              {(
                [
                  { id: 'all', label: 'All', count: data.summary.total },
                  { id: 'block', label: 'Block', count: data.summary.block },
                  { id: 'review', label: 'Review', count: data.summary.review },
                  { id: 'pass', label: 'Pass', count: data.summary.pass },
                  { id: 'unindexed', label: 'Not indexed', count: data.summary.unindexed },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={filter === tab.id}
                  className={`verdict-tab ${filter === tab.id ? 'active' : ''}`}
                  onClick={() => setFilter(tab.id)}
                >
                  <span className="verdict-tab-count">{tab.count}</span>
                  <span className="verdict-tab-label">{tab.label}</span>
                </button>
              ))}
            </div>

            <div className="export-actions">
              <button type="button" className="btn-outline" onClick={() => void copyCleanedConfig()}>
                {copiedClean ? <Check size={15} /> : <Copy size={15} />}
                {copiedClean ? 'Copied mcp.json' : 'Export cleaned mcp.json'}
              </button>
              <button
                type="button"
                className="btn-outline"
                onClick={downloadCleanedConfig}
                aria-label="Download cleaned mcp.json"
                style={{ width: 'auto' }}
              >
                <Download size={15} />
              </button>
            </div>
          </div>

          <div className="ledger-list">
            <div className="ledger-head">
              <div>Server</div>
              <div>Verdict</div>
              <div>30-day probes</div>
              <div>Observed finding</div>
              <div style={{ textAlign: 'right' }}>Action</div>
            </div>

            {visibleResults.map((item) => {
              const showEv = Boolean(expandedEvidence[item.key]);
              const showRep = Boolean(expandedReplace[item.key]);
              const canReplace = item.verdict === 'block' || item.verdict === 'review';

              return (
                <div key={item.key} className="ledger-row-wrap">
                  <div className="ledger-row">
                    <div className="server-identity">
                      <div className="server-name">{item.key}</div>
                      <div className="server-target" title={item.target}>
                        {item.target}
                      </div>
                    </div>

                    <div className="verdict-cell">
                      <span className={`verdict-stamp ${item.verdict}`}>
                        <VerdictIcon verdict={item.verdict} />
                        {verdictLabel(item.verdict)}
                      </span>
                      <span className="status-sublabel">{item.statusLabel}</span>
                    </div>

                    <ReliabilityStrip
                      days={item.evidence?.days ?? []}
                      probes={item.evidence?.probes ?? 0}
                      okCount={item.evidence?.okCount ?? 0}
                      successRate={item.evidence?.successRate ?? null}
                      p50Ms={item.evidence?.p50Ms ?? null}
                    />

                    <div className="reason-cell">{item.headlineReason}</div>

                    <div className="row-actions">
                      {canReplace && (
                        <button
                          type="button"
                          className="btn-row primary-fix"
                          onClick={() => toggleReplace(item.key)}
                        >
                          <ArrowRightLeft size={14} />
                          {showRep ? 'Hide replacements' : 'Find live replacement'}
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn-row"
                        onClick={() => toggleEvidence(item.key)}
                      >
                        {showEv ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                        {showEv ? 'Hide evidence' : 'Inspect evidence'}
                      </button>
                    </div>
                  </div>

                  {showRep && <ReplacementDrawer item={item} onSwap={handleSwap} />}
                  {showEv && <EvidenceDrawer item={item} />}
                </div>
              );
            })}
          </div>

          <div className="ledger-footer">
            <span>
              How are these verdicts generated? Every observation comes live from Wellknown&apos;s scheduled MCP &amp;
              HTTP probes — never self-reported claims.
            </span>
            <span>Checked {data.checkedAt.slice(0, 19).replace('T', ' ')} UTC</span>
          </div>
        </section>
      )}

      <AgentApiModal open={modalOpen} onClose={() => setModalOpen(false)} />
    </div>
  );
}
