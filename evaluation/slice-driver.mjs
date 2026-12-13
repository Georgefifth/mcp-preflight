import pw from '/home/yap/Hack/agent-stack-48/scripts/browser/node_modules/playwright/index.js';
const { chromium } = pw;
import fs from 'node:fs';

const BASE = 'https://mcp-preflight.vercel.app';
const OUT = '/home/yap/Hack/agent-stack-48/evaluation';
const custom5 = JSON.stringify({
  mcpServers: {
    context7: { url: 'https://mcp.context7.com/mcp' },
    github: { url: 'https://api.githubcopilot.com/mcp' },
    'weather-history': { url: 'https://weather-history.zovo.one/mcp' },
    memory: { command: 'npx', args: ['-y', '@modelcontextprotocol/server-memory'] },
    firecrawl: { url: 'https://mcp.firecrawl.dev/v2/mcp' },
  },
}, null, 2);

const log = (...a) => console.log(...a);
const results = { steps: [], errors: [] };

function record(name, ok, detail) {
  results.steps.push({ name, ok, detail });
  log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' :: ' + detail : ''}`);
}

const browser = await chromium.launch();
try {
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await ctx.newPage();
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => consoleErrors.push('pageerror: ' + e.message));

  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  const ta = page.locator('textarea.config-textarea');
  await ta.waitFor({ state: 'visible', timeout: 15000 });

  // ---- Edge: empty editor ----
  await ta.fill('');
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForTimeout(400);
  let bodyText = await page.locator('body').innerText();
  const emptyOk = /paste an mcp\.json|mcpServers/i.test(bodyText) && (await ta.inputValue()) === '';
  const focusedEmpty = await page.evaluate(() => document.activeElement && document.activeElement.tagName === 'TEXTAREA');
  record('empty editor prompt + focus', emptyOk && focusedEmpty, `msgPresent=${emptyOk} focused=${focusedEmpty}`);

  // ---- Edge: malformed JSON ----
  await ta.fill('{ not valid json ');
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForTimeout(400);
  bodyText = await page.locator('body').innerText();
  const keptText = (await ta.inputValue()).includes('not valid json');
  const invalidMsg = /invalid json/i.test(bodyText);
  record('malformed JSON inline error + text kept', invalidMsg && keptText, `invalidMsg=${invalidMsg} kept=${keptText}`);

  // ---- Edge: missing mcpServers ----
  await ta.fill('{"foo": 1}');
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForTimeout(400);
  bodyText = await page.locator('body').innerText();
  const missingMsg = /missing \\?"mcpServers/i.test(bodyText) || /Missing "mcpServers"/i.test(bodyText);
  record('missing mcpServers error', missingMsg, `msg=${missingMsg}`);

  // ---- Representative: custom 5-server config ----
  await ta.fill(custom5);
  const t0 = Date.now();
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.locator('.ledger-row').first().waitFor({ state: 'visible', timeout: 15000 });
  // wait for 5 rows
  await page.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 5, { timeout: 15000 });
  const elapsed = Date.now() - t0;
  record('custom 5-server audit renders 5 rows', true, `${elapsed}ms`);
  bodyText = await page.locator('body').innerText();
  record('summary counts present', /\bBlock\b/.test(bodyText) && /\bReview\b/.test(bodyText) && /Not indexed/i.test(bodyText));
  record('memory labeled Not indexed (local package)', /Not indexed \(local package\)/i.test(bodyText));
  record('weather-history blocked unreachable', /Unreachable/i.test(bodyText) && /BLOCK|Block/.test(bodyText));
  record('github needs sign-in', /Reachable · needs sign-in/i.test(bodyText) || /needs sign-in/i.test(bodyText));
  record('firecrawl tool-surface drift reason', /36 tool-surface changes/i.test(bodyText));

  // ---- Evidence drawer for context7 ----
  const ctxRow = page.locator('.ledger-row', { hasText: 'context7' }).first();
  await ctxRow.getByRole('button', { name: /Inspect evidence/i }).click();
  await page.waitForTimeout(400);
  // drawer text near context7 row
  const ctxWrap = page.locator('.ledger-row-wrap', { hasText: 'context7' }).first();
  const ctxDrawerText = await ctxWrap.innerText();
  const hasToolNames = /query-docs|resolve-library-id/i.test(ctxDrawerText);
  const hasProbeStats = /60\/60|60 checks|60 probes|okCount/i.test(ctxDrawerText) && /88\s*ms|p50/i.test(ctxDrawerText);
  const hasWellknownLink = /Observed by Wellknown/i.test(ctxDrawerText);
  // link href
  let linkOk = false;
  const links = await ctxWrap.locator('a').all();
  for (const l of links) {
    const href = await l.getAttribute('href');
    const txt = (await l.innerText()).trim();
    if (href && /wellknown\.network/i.test(href) && /Observed by Wellknown/i.test(txt)) linkOk = true;
  }
  record('context7 evidence drawer: tool names', hasToolNames, ctxDrawerText.slice(0, 160).replace(/\s+/g, ' '));
  record('context7 evidence drawer: probe stats', hasProbeStats);
  record('context7 evidence drawer: Observed by Wellknown link -> wellknown.network', linkOk);
  // collapse evidence again
  await ctxRow.getByRole('button', { name: /Hide evidence/i }).click().catch(() => {});

  // ---- Firecrawl evidence (contract names firecrawl_search) ----
  const fcRow = page.locator('.ledger-row', { hasText: 'firecrawl' }).first();
  await fcRow.getByRole('button', { name: /Inspect evidence/i }).click();
  await page.waitForTimeout(400);
  const fcWrap = page.locator('.ledger-row-wrap', { hasText: 'firecrawl' }).first();
  const fcText = await fcWrap.innerText();
  record('firecrawl evidence shows firecrawl_search + dates + probe stats',
    /firecrawl_search/i.test(fcText) && /2026-12-10|2026-12/.test(fcText) && /61\/61|61 checks|61 probes/i.test(fcText),
    fcText.slice(0, 160).replace(/\s+/g, ' '));
  await page.screenshot({ path: `${OUT}/round1-firecrawl-evidence.png`, fullPage: true }).catch(() => {});
  await fcRow.getByRole('button', { name: /Hide evidence/i }).click().catch(() => {});

  // ---- Replacement swap for weather-history ----
  const whRow = page.locator('.ledger-row', { hasText: 'weather-history' }).first();
  await whRow.getByRole('button', { name: /Find live replacement/i }).click();
  // wait for at least one candidate with Swap into config
  const swapBtn = page.getByRole('button', { name: /Swap into config/i }).first();
  await swapBtn.waitFor({ state: 'visible', timeout: 30000 });
  const whWrap = page.locator('.ledger-row-wrap', { hasText: 'weather-history' }).first();
  const whDrawer = await whWrap.innerText();
  record('resolve shows live candidate(s) with uptime', /live/i.test(whDrawer) && /%|uptime|success/i.test(whDrawer));
  await swapBtn.click();
  // after swap, textarea is rewritten and audit re-runs
  await page.waitForTimeout(2500);
  const newText = await ta.inputValue();
  let parses = false, hasSwapped = false, noWeather = false;
  try {
    const parsed = JSON.parse(newText);
    parses = true;
    const keys = Object.keys(parsed.mcpServers || {});
    hasSwapped = !keys.includes('weather-history') && keys.length === 5;
    noWeather = !keys.includes('weather-history');
    results.swapKeys = keys;
  } catch (e) { parses = false; results.swapParseError = String(e); }
  record('swap updates editor with valid JSON (weather-history replaced)', parses && hasSwapped, `keys=${JSON.stringify(results.swapKeys)}`);

  // Export enabled + copy path: button label switches after copy; just assert button exists and config exported text parses
  const exportBtn = page.getByRole('button', { name: /Export cleaned mcp\.json|Copied mcp\.json/i }).first();
  const exportVisible = await exportBtn.isVisible().catch(() => false);
  // emulate export by reading the exact textarea contents (what copy/download writes)
  let exportParses = false;
  try { JSON.parse(newText); exportParses = true; } catch {}
  record('Export cleaned mcp.json available; exported JSON parses', exportVisible && exportParses);

  await page.screenshot({ path: `${OUT}/round1-after-swap.png`, fullPage: true }).catch(() => {});

  record('no console errors during flow', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '));

  // ---- Mobile overflow ----
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const mp = await mctx.newPage();
  await mp.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  await mp.locator('textarea.config-textarea').fill(custom5);
  await mp.getByRole('button', { name: /Run preflight check/i }).click();
  await mp.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 5, { timeout: 15000 }).catch(() => {});
  const overflow = await mp.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  record('mobile 390 no horizontal overflow', overflow.sw <= overflow.cw + 1, JSON.stringify(overflow));
  await mp.screenshot({ path: `${OUT}/round1-mobile.png`, fullPage: true }).catch(() => {});
} catch (e) {
  record('driver exception', false, String(e && e.stack || e));
} finally {
  await browser.close();
}

fs.writeFileSync(`${OUT}/slice-driver-results.json`, JSON.stringify(results, null, 2));
const failed = results.steps.filter(s => !s.ok);
log(`\n${failed.length === 0 ? 'ALL PASS' : failed.length + ' FAILED'} (${results.steps.length} checks)`);
process.exit(failed.length === 0 ? 0 : 1);
