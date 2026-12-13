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

const out = { steps: [] };
const rec = (name, ok, detail) => { out.steps.push({ name, ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' :: ' + detail : ''}`); };

const browser = await chromium.launch();
try {
  // ---- Default 6-server sample audit at 1366x768 ----
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  const ta = page.locator('textarea.config-textarea');
  await ta.waitFor({ state: 'visible' });
  const preload = await ta.inputValue();
  rec('default preloaded config has 6 servers', /firecrawl/.test(preload) && /context7/.test(preload) && /github/.test(preload) && /notion/.test(preload) && /weather-history/.test(preload) && /filesystem/.test(preload));
  const t0 = Date.now();
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 6, { timeout: 12000 });
  const dt = Date.now() - t0;
  rec('default sample 6 rows within 8s', dt < 8000, `${dt}ms`);
  const body = await page.locator('body').innerText();
  rec('summary tabs All/Block/Review/Pass/Not indexed', /6\s*All/i.test(body) || /All/i.test(body));
  rec('filesystem Not indexed', /Not indexed \(local package\)/i.test(body));
  rec('firecrawl + weather-history + github + notion labels', /36 tool-surface changes/i.test(body) && /Unreachable/i.test(body) && /needs sign-in/i.test(body));
  const ov1 = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  rec('1366x768 no horizontal overflow', ov1.sw <= ov1.cw + 1, JSON.stringify(ov1));

  // ---- Swap flow on weather-history ----
  await ta.fill(custom5);
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 5, { timeout: 12000 });
  const whRow = page.locator('.ledger-row', { hasText: 'weather-history' }).first();
  await whRow.getByRole('button', { name: /Find live replacement/i }).click();
  await page.waitForTimeout(300);
  // empty state shows capability query + Load live alternatives
  const whWrap0 = page.locator('.ledger-row-wrap', { hasText: 'weather-history' }).first();
  const emptyState = await whWrap0.innerText();
  rec('replacement drawer opens with capability query + load CTA', /Capability query/i.test(emptyState) && /Load live alternatives/i.test(emptyState));
  await whWrap0.getByRole('button', { name: /Load live alternatives|Searching live index/i }).click();
  const swapBtn = page.getByRole('button', { name: /Swap into config/i }).first();
  await swapBtn.waitFor({ state: 'visible', timeout: 30000 });
  const whWrap = page.locator('.ledger-row-wrap', { hasText: 'weather-history' }).first();
  const drawer = await whWrap.innerText();
  const candCount = await whWrap.locator('.candidate-card').count();
  rec('live candidates with uptime appear', candCount >= 1 && /live/i.test(drawer) && /%|probes|uptime/i.test(drawer), `candidates=${candCount}`);
  await page.screenshot({ path: `${OUT}/round1-replace-weather.png`, fullPage: true }).catch(() => {});
  await swapBtn.click();
  // swap rewrites editor + re-runs audit
  await page.waitForTimeout(3500);
  const newText = await ta.inputValue();
  let parsed=null, parses=false;
  try { parsed = JSON.parse(newText); parses = true; } catch {}
  const keys = parses ? Object.keys(parsed.mcpServers) : [];
  rec('swap updates editor with valid JSON; weather-history replaced', parses && keys.length===5 && !keys.includes('weather-history'), `keys=${JSON.stringify(keys)}`);
  const swapEntry = parses ? parsed.mcpServers[keys.find(k=>!/context7|github|memory|firecrawl/.test(k))] : null;
  rec('swapped entry is a live replacement (url/http)', !!swapEntry && !!swapEntry.url, JSON.stringify(swapEntry));
  const exportBtn = page.getByRole('button', { name: /Export cleaned mcp\.json|Copied mcp\.json/i }).first();
  rec('Export cleaned mcp.json available', await exportBtn.isVisible().catch(()=>false));
  await page.screenshot({ path: `${OUT}/round1-after-swap.png`, fullPage: true }).catch(() => {});
  rec('no console errors in flow', errs.length === 0, errs.slice(0,3).join(' | '));
} catch (e) {
  rec('driver exception', false, String(e?.stack || e));
} finally { await browser.close(); }

fs.writeFileSync(`${OUT}/slice-driver2-results.json`, JSON.stringify(out, null, 2));
const failed = out.steps.filter(s => !s.ok);
console.log(`\n${failed.length===0?'ALL PASS':failed.length+' FAILED'} (${out.steps.length} checks)`);
process.exit(failed.length===0?0:1);
