import pw from '/home/yap/Hack/agent-stack-48/scripts/browser/node_modules/playwright/index.js';
const { chromium } = pw;

const BASE = 'https://mcp-preflight.vercel.app';
const OUT = '/home/yap/Hack/agent-stack-48/evaluation';
const out = { steps: [] };
const rec = (name, ok, detail) => {
  out.steps.push({ name, ok, detail: detail || '' });
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' :: ' + detail : ''}`);
};

const browser = await chromium.launch();
try {
  // ---------- DESKTOP 1440x900 ----------
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', (e) => errs.push('pageerror: ' + e.message));

  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  const ta = page.locator('textarea.config-textarea');
  await ta.waitFor({ state: 'visible' });
  const preload = await ta.inputValue();
  rec('first screen: preloaded 6-server config', /firecrawl/.test(preload) && /filesystem/.test(preload));

  const t0 = Date.now();
  await page.getByRole('button', { name: /Run preflight check/i }).click();
  await page.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 6, { timeout: 12000 });
  const dt = Date.now() - t0;
  rec('6 rows render within 8s', dt < 8000, `${dt}ms`);

  const body = await page.locator('body').innerText();
  rec('summary + verdicts present', /All/i.test(body) && /Not indexed \(local package\)/i.test(body) && /Unreachable/i.test(body) && /needs sign-in/i.test(body));
  rec('firecrawl drift reason', /tool-surface changes/i.test(body));

  // Evidence drawer link (P3 improvement)
  const fcRow = page.locator('.ledger-row', { hasText: 'firecrawl' }).first();
  await fcRow.getByRole('button', { name: /Inspect evidence/i }).click();
  await page.waitForTimeout(400);
  const fcWrap = page.locator('.ledger-row-wrap', { hasText: 'firecrawl' }).first();
  const evText = await fcWrap.innerText();
  rec('evidence link says "Observed by Wellknown — view full ledger"', /Observed by Wellknown — view full ledger/.test(evText));
  rec('evidence names a changed tool', /firecrawl_search|query-docs|query_docs/i.test(evText));
  await page.screenshot({ path: `${OUT}/final-desktop.png`, fullPage: false });
  rec('saved evaluation/final-desktop.png', true);

  // Replacement auto-load WITHOUT second click (P2 improvement)
  const whRow = page.locator('.ledger-row', { hasText: 'weather-history' }).first();
  const tr = Date.now();
  await whRow.getByRole('button', { name: /Find live replacement/i }).click();
  const swapBtn = page.locator('.ledger-row-wrap', { hasText: 'weather-history' }).getByRole('button', { name: /Swap into config/i }).first();
  let autoLoaded = true;
  try {
    await swapBtn.waitFor({ state: 'visible', timeout: 20000 });
  } catch { autoLoaded = false; }
  const autoMs = Date.now() - tr;
  rec('Find live replacement auto-loads alternatives (no 2nd click)', autoLoaded, `${autoMs}ms`);
  const whWrap = page.locator('.ledger-row-wrap', { hasText: 'weather-history' }).first();
  const whText = await whWrap.innerText();
  rec('candidate shows live status', /live|uptime|%\s*uptime/i.test(whText));

  // Swap into config + export
  await swapBtn.click();
  await page.waitForTimeout(500);
  const ta2 = await ta.inputValue();
  rec('Swap into config updates editor', /precip\.ai|pianam|weather-forecast/i.test(ta2) && !/weather-history\.zovo/.test(ta2));
  const exportEnabled = await page.getByRole('button', { name: /Export cleaned mcp\.json/i }).isEnabled().catch(() => false);
  rec('Export cleaned mcp.json enabled', exportEnabled);

  const ov = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  rec('desktop no horizontal overflow', ov.sw <= ov.cw + 1, JSON.stringify(ov));
  rec('desktop zero console errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await ctx.close();

  // ---------- MOBILE 390x844 ----------
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const mp = await mctx.newPage();
  const merrs = [];
  mp.on('console', (m) => { if (m.type() === 'error') merrs.push(m.text()); });
  mp.on('pageerror', (e) => merrs.push('pageerror: ' + e.message));
  await mp.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  await mp.locator('textarea.config-textarea').waitFor({ state: 'visible' });
  await mp.getByRole('button', { name: /Run preflight check/i }).click();
  await mp.waitForFunction(() => document.querySelectorAll('.ledger-row').length === 6, { timeout: 12000 });
  const mov = await mp.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  rec('mobile 390 no horizontal overflow', mov.sw <= mov.cw + 1, JSON.stringify(mov));
  rec('mobile zero console errors', merrs.length === 0, merrs.slice(0, 3).join(' | '));
  await mp.screenshot({ path: `${OUT}/final-mobile.png`, fullPage: false });
  rec('saved evaluation/final-mobile.png', true);
  await mctx.close();

  const passed = out.steps.filter((s) => s.ok).length;
  console.log(`\n${passed}/${out.steps.length} passed`);
} finally {
  await browser.close();
}
