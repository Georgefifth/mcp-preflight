import React from 'react';
import { AbsoluteFill, Sequence, staticFile } from 'remotion';
import { Audio } from '@remotion/media';
import timeline from './timeline.json';
import detectedTheme from './detected-theme.json';
import { resolveTheme } from './kit/themes.js';
import {
  ThemeRoot,
  SceneTransition,
  CardFlipStamp,
  FullBleedStage,
  LiveDataFlow,
  CallbackClosing,
  CaptionBar,
} from './kit/primitives.jsx';

const CORNER_PILLS = {
  'live-audit': {
    kicker: 'STEP 01 · AUDIT',
    text: '6 servers scored in <2s from live probes',
    position: 'bottom-right',
  },
  'live-evidence': {
    kicker: 'STEP 02 · EVIDENCE',
    text: '36 tool changes · silent version drift',
    position: 'bottom-right',
  },
  'live-replace': {
    kicker: 'STEP 03 · REPLACE',
    text: 'Dead endpoint swapped for live Wellknown server',
    position: 'bottom-right',
  },
  'live-agent-mcp': {
    kicker: 'STEP 04 · AGENT MCP',
    text: 'Streamable HTTP JSON-RPC (/api/mcp)',
    position: 'bottom-right',
  },
};

const TOP_LABELS = {
  'live-audit': 'Instant Config Audit',
  'live-evidence': 'Tool-Surface Diff Ledger',
  'live-replace': 'Live Replacement & Export',
  'live-agent-mcp': 'Programmatic Agent Endpoint',
};

function renderBeat(beat) {
  if (beat.kind === 'hook') {
    return (
      <CardFlipStamp
        brand="MCP Preflight"
        kicker="Agent Supply-Chain Hygiene"
        headline="Your mcp.json looks clean. Its servers might not be."
        subline="Remote MCP endpoints go dark or change tool definitions after you approve them."
        frontCard={{
          tag: 'mcp.json',
          badge: '6 servers',
          title: 'Copied from README',
          meta: 'firecrawl · context7 · github · notion · weather · filesystem',
          rows: [
            { label: 'Connection test', value: 'Not checked yet' },
            { label: 'Tool definitions', value: 'Assumed static' },
            { label: 'Auth boundaries', value: 'Undisclosed' },
          ],
        }}
        backCard={{
          tag: 'WELLKNOWN PROBES',
          badge: '30-day ledger',
          title: 'What probes actually saw',
          detail: '1 endpoint dead for 6 days · 36 tool changes on Firecrawl (some with zero version bump) · 2 behind OAuth.',
          quote: 'Audit before your agent connects — not after a tool breaks.',
          source: 'Observed by Wellknown · 122,664 records indexed',
        }}
        stampText="AUDIT FIRST"
        stampTone="danger"
        flipAtFrame={Math.min(72, Math.floor(beat.frames * 0.35))}
        stampAtFrame={Math.min(135, Math.floor(beat.frames * 0.62))}
      />
    );
  }

  if (beat.kind === 'live') {
    const clickFrames = (beat.focusFrames || []).slice(0, 2).map((f) => Math.max(8, f.frame - 10));
    const zoomKfs = (beat.focusFrames || []).slice(0, 1).map((f) => ({
      fromFrame: Math.max(10, f.frame - 12),
      toFrame: Math.min(beat.frames - 18, f.frame + 95),
      scale: 1.14,
      originX: f.rect ? Math.min(82, Math.max(18, f.rect.xPct + f.rect.wPct / 2)) : 60,
      originY: f.rect ? Math.min(82, Math.max(18, f.rect.yPct + f.rect.hPct / 2)) : 50,
    }));

    return (
      <FullBleedStage
        videoSrc={`clip-${beat.segment}.mp4`}
        zoomKeyframes={zoomKfs}
        clickFrames={clickFrames}
        cornerPill={CORNER_PILLS[beat.segment] || null}
        topBar={{
          brand: 'MCP Preflight',
          context: TOP_LABELS[beat.segment] || 'Live Walkthrough',
          badge: 'Observed by Wellknown',
        }}
      />
    );
  }

  if (beat.kind === 'proof') {
    const stepSpan = Math.floor(beat.frames / 4);
    return (
      <LiveDataFlow
        brand="MCP Preflight"
        kicker="Architecture & Wellknown API"
        headline="Four Wellknown signals power every verdict in under 2 seconds"
        steps={[
          {
            phase: '01 · PARSE',
            title: 'Paste Config',
            body: 'Extract URLs & local stdio packages cleanly.',
          },
          {
            phase: '02 · MATCH',
            title: 'URL / Pkg Lookup',
            body: 'GET /search by exact host or npm name.',
          },
          {
            phase: '03 · AUDIT',
            title: 'Probes & History',
            body: 'GET /status (30d) + /history (diffs).',
          },
          {
            phase: '04 · FIX',
            title: 'Resolve & Swap',
            body: 'POST /resolve live replacements + /api/mcp.',
          },
        ]}
        stepFrames={[0, stepSpan, stepSpan * 2, stepSpan * 3]}
        sampleStates={[
          {
            label: 'Input config entry',
            fields: {
              server: 'firecrawl',
              endpoint: 'https://mcp.firecrawl.dev/v2/mcp',
              localPkg: '@modelcontextprotocol/server-filesystem',
            },
          },
          {
            label: 'Deterministic Wellknown match',
            fields: {
              firecrawl: 'ag_8y5mpf25c7q8 (matched by host)',
              filesystem: 'Not indexed (zero false positives)',
            },
          },
          {
            label: 'Observed 30-day telemetry',
            fields: {
              uptime: '61 / 61 probes (100% · 89 ms p50)',
              drift: '36 tool_surface_changed events',
              github: '60 / 60 auth_boundary (needs sign-in)',
            },
          },
          {
            label: 'Live swap & agent parity',
            fields: {
              replaced: 'weather-history → weather-forecast-for-ai-agents',
              agentMcp: 'POST /api/mcp (21/21 Vitest · 6/6 fixtures)',
            },
          },
        ]}
        footerStats={[
          { label: 'Wellknown index', value: '122,664 records' },
          { label: 'Live endpoints', value: '44,206' },
          { label: 'Unit & fixture proof', value: '21/21 tests · 6/6 cases' },
        ]}
      />
    );
  }

  return (
    <CallbackClosing
      brand="MCP Preflight"
      headline="Verify every tool before your agent connects."
      subline="Stateless browser audit, one-click live replacements, and a Streamable HTTP MCP endpoint."
      delta={{
        beforeLabel: 'Blind mcp.json',
        beforeValue: '1 dead · 36 silent diffs',
        afterLabel: 'After Preflight',
        afterValue: 'Verified & swapped',
      }}
      liveUrl="https://mcp-preflight.vercel.app"
      repoUrl="https://github.com/Georgefifth/mcp-preflight"
      footnote="MIT Licensed · Built on Wellknown (wellknown.network)"
    />
  );
}

export function DemoVideo() {
  const theme = resolveTheme(detectedTheme, 'editorial-light', {
    bg: '#FAF8F3',
    surface: '#FFFFFF',
    ink: '#111111',
    muted: '#57534E',
    accent: '#D7261E',
    accentSoft: '#FEF2F2',
    rule: '#CFCABD',
    stageBg: '#14110F',
    stageInk: '#FAF8F3',
  });

  return (
    <ThemeRoot theme={theme}>
      <AbsoluteFill>
        <Audio src={staticFile(timeline.mixAudioFile)} />
        {timeline.beats.map((beat, idx) => (
          <Sequence key={beat.id} from={beat.from} durationInFrames={beat.frames}>
            <SceneTransition
              durationInFrames={beat.frames}
              fadeInFrames={idx === 0 ? 0 : 8}
              fadeOutFrames={idx === timeline.beats.length - 1 ? 0 : 8}
            >
              {renderBeat(beat)}
            </SceneTransition>
          </Sequence>
        ))}
        <CaptionBar captions={timeline.captions || []} fps={timeline.fps || 30} mode="slim-bottom" />
      </AbsoluteFill>
    </ThemeRoot>
  );
}
