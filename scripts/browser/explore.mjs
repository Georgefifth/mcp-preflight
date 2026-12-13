#!/usr/bin/env node
// Bounded deterministic Playwright UI state explorer.
//
//   node scripts/browser/explore.mjs <url> [--out evidence/explore] [--seed 42] [--steps 20] [--timeout 30000] [--no-replay]
//
// Exit codes:
//   0   no reproducible invariant violations
//   1   reproducible crash, error literal, 5xx failure, or mobile overflow
//   2   invalid args, unreachable URL, or browser infrastructure failure

import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const args = process.argv.slice(2);
const url = args.find((a) => !a.startsWith("--"));
const hasFlag = (name) => args.includes(`--${name}`);
const opt = (name, def) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 && args[i + 1] ? args[i + 1] : def;
};

if (!url) {
  console.error("usage: explore.mjs <url> [--out dir] [--seed 42] [--steps 20] [--timeout 30000] [--no-replay]");
  process.exit(2);
}

const outDir = opt("out", "evidence/explore");
const seed = parseInt(opt("seed", "42"), 10) || 42;
const maxSteps = Math.max(1, parseInt(opt("steps", "20"), 10) || 20);
const timeoutMs = Math.max(5000, parseInt(opt("timeout", "30000"), 10) || 30000);
const noReplay = hasFlag("no-replay");

fs.mkdirSync(outDir, { recursive: true });

function mulberry32(a) {
  let t = a >>> 0;
  return function next() {
    t += 0x6D2B79F5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

const VIEWPORTS = [
  { name: "desktop", width: 1366, height: 625, hasTouch: false },
  { name: "mobile", width: 390, height: 844, hasTouch: true },
];

const EDGE_INPUTS = [
  "",
  "A".repeat(200),
  "Test <>&\"' 日本語 🚀",
  "-999999",
];

let targetOrigin;
try {
  targetOrigin = new URL(url).origin;
} catch {
  console.error(`Invalid URL: ${url}`);
  process.exit(2);
}

async function discoverCandidates(page, origin) {
  return page.evaluate((baseOrigin) => {
    const isVisible = (el) => {
      const cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.05) return false;
      const r = el.getBoundingClientRect();
      return r.width > 1 && r.height > 1;
    };
    const out = [];
    const nodes = document.querySelectorAll("button, a[href], input, textarea, select, [role='button'], [role='tab']");
    nodes.forEach((el, domIdx) => {
      if (!isVisible(el)) return;
      if (el.disabled || el.getAttribute("aria-disabled") === "true") return;
      const tag = el.tagName.toLowerCase();
      if (tag === "input") {
        const type = (el.getAttribute("type") || "text").toLowerCase();
        if (type === "file" || type === "hidden") return;
      }
      if (tag === "a") {
        const href = el.getAttribute("href") || "";
        const target = (el.getAttribute("target") || "").toLowerCase();
        if (target === "_blank" || /^(mailto:|tel:|javascript:)/i.test(href)) return;
        try {
          const resolved = new URL(href, window.location.href);
          if (resolved.origin !== baseOrigin) return;
        } catch {
          return;
        }
      }
      el.setAttribute("data-explore-idx", String(out.length));
      const label = (el.getAttribute("aria-label") || el.innerText || el.getAttribute("placeholder") || el.getAttribute("name") || tag).replace(/\s+/g, " ").trim().slice(0, 60);
      const inputType = tag === "input" ? (el.getAttribute("type") || "text").toLowerCase() : "";
      out.push({
        idx: out.length,
        domIdx,
        tag,
        role: el.getAttribute("role") || "",
        inputType,
        label,
      });
    });
    return out;
  }, targetOrigin);
}

async function checkInvariants(page, vp, tracking) {
  if (tracking.pageErrors.length > 0) {
    return { invariant: "zero_page_errors", detail: tracking.pageErrors[0] };
  }
  if (tracking.consoleErrors.length > 0) {
    return { invariant: "zero_console_errors", detail: tracking.consoleErrors[0] };
  }
  if (tracking.serverErrors.length > 0) {
    return { invariant: "zero_5xx_or_asset_failures", detail: tracking.serverErrors[0] };
  }

  const dom = await page.evaluate(() => {
    const bodyText = (document.body?.innerText || "").replace(/\s+/g, " ").trim();
    const visibleControls = Array.from(
      document.querySelectorAll("h1, h2, h3, button, a, input, select, textarea, [role='button'], [role='main']")
    ).filter((el) => {
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== "none" && cs.visibility !== "hidden" && r.width > 0 && r.height > 0;
    }).length;
    const errorOverlay = Boolean(
      document.querySelector("vite-error-overlay, #nextjs__container_errors_label, [data-nextjs-dialog]")
    );
    const literalMatch = bodyText.match(/\bNaN\b|\bundefined\b|\[object Object\]/);
    return {
      textLen: bodyText.length,
      visibleControls,
      errorOverlay,
      literal: literalMatch ? literalMatch[0] : null,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    };
  });

  if (dom.errorOverlay) {
    return { invariant: "no_error_overlay", detail: "Framework runtime error overlay detected in DOM" };
  }
  if (dom.textLen === 0 && dom.visibleControls === 0) {
    return { invariant: "no_blank_screen", detail: "Page body text and visible controls are both empty (blank screen)" };
  }
  if (dom.literal) {
    return { invariant: "no_error_literals", detail: `Leaked runtime error literal in visible text: ${dom.literal}` };
  }
  if (vp.width <= 420 && dom.scrollWidth > dom.innerWidth + 2) {
    return {
      invariant: "mobile_no_horizontal_overflow",
      detail: `scrollWidth ${dom.scrollWidth}px exceeds viewport ${dom.innerWidth}px`,
    };
  }
  return null;
}

function attachTrackers(page) {
  const tracking = { pageErrors: [], consoleErrors: [], serverErrors: [] };
  page.on("pageerror", (err) => {
    tracking.pageErrors.push(err?.message || String(err));
  });
  page.on("console", (msg) => {
    if (msg.type() === "error") tracking.consoleErrors.push(msg.text());
  });
  page.on("response", (res) => {
    try {
      const u = new URL(res.url());
      if (u.origin === targetOrigin && res.status() >= 500) {
        tracking.serverErrors.push(`HTTP ${res.status()} at ${u.pathname}`);
      }
    } catch {
      // ignore non-standard URLs
    }
  });
  page.on("requestfailed", (req) => {
    try {
      const u = new URL(req.url());
      const rt = req.resourceType();
      if (u.origin === targetOrigin && ["document", "script", "stylesheet"].includes(rt)) {
        tracking.serverErrors.push(`Failed ${rt} request: ${u.pathname} (${req.failure()?.errorText || "error"})`);
      }
    } catch {
      // ignore
    }
  });
  return tracking;
}

async function performStep(page, stepSpec) {
  if (stepSpec.action === "reload") {
    await page.reload({ waitUntil: "domcontentloaded", timeout: timeoutMs });
    await page.waitForTimeout(100);
    return;
  }
  await discoverCandidates(page, targetOrigin);
  const loc = page.locator(`[data-explore-idx="${stepSpec.targetIdx}"]`).first();
  if (await loc.count() === 0) {
    return;
  }
  if (stepSpec.action === "dblclick") {
    await loc.dblclick({ timeout: 5000 });
  } else if (stepSpec.action === "click") {
    await loc.click({ timeout: 5000 });
  } else if (stepSpec.action === "fill") {
    await loc.fill(stepSpec.value ?? "", { timeout: 5000 });
  } else if (stepSpec.action === "check") {
    const checked = await loc.isChecked().catch(() => false);
    if (checked) await loc.uncheck({ timeout: 5000 });
    else await loc.check({ timeout: 5000 });
  } else if (stepSpec.action === "select") {
    const values = await loc.evaluate((el) => Array.from(el.options || []).map((o) => o.value).filter(Boolean));
    if (values.length > 0) {
      const chosen = values[stepSpec.optionIdx % values.length];
      await loc.selectOption(chosen, { timeout: 5000 });
    }
  }
  await page.waitForTimeout(80);
}

async function exploreViewport(browser, vp, rng) {
  const context = await browser.newContext({
    viewport: { width: vp.width, height: vp.height },
    hasTouch: vp.hasTouch,
  });
  const page = await context.newPage();
  const tracking = attachTrackers(page);
  const trace = [];

  try {
    const resp = await page.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    if (!resp || resp.status() >= 500) {
      throw new Error(`Initial navigation returned ${resp ? resp.status() : "no response"}`);
    }
  } catch (err) {
    await context.close();
    return { infraError: `Failed to load ${url} (${vp.name}): ${err.message}` };
  }

  await page.waitForTimeout(150);
  const initialViolation = await checkInvariants(page, vp, tracking);
  if (initialViolation) {
    const pngPath = path.join(outDir, `failure-${vp.name}-step-0.png`);
    await page.screenshot({ path: pngPath, animations: "disabled" }).catch(() => {});
    await context.close();
    return {
      viewport: vp.name,
      trace,
      violation: { step: 0, ...initialViolation, screenshot: pngPath },
    };
  }

  const reloadStep = Math.max(2, Math.floor(maxSteps / 2));
  for (let step = 1; step <= maxSteps; step++) {
    let spec;
    if (step === reloadStep) {
      spec = { step, action: "reload", label: "page.reload()" };
    } else {
      const candidates = await discoverCandidates(page, targetOrigin);
      if (candidates.length === 0) break;
      const pick = candidates[Math.floor(rng() * candidates.length)];
      if (pick.tag === "select") {
        spec = {
          step,
          action: "select",
          targetIdx: pick.idx,
          optionIdx: Math.floor(rng() * 10),
          label: `${pick.tag}:${pick.label}`,
        };
      } else if (pick.tag === "input" && ["checkbox", "radio"].includes(pick.inputType)) {
        spec = { step, action: "check", targetIdx: pick.idx, label: `${pick.tag}:${pick.label}` };
      } else if (pick.tag === "textarea" || (pick.tag === "input" && !["button", "submit", "reset"].includes(pick.inputType))) {
        const val = EDGE_INPUTS[Math.floor(rng() * EDGE_INPUTS.length)];
        spec = { step, action: "fill", targetIdx: pick.idx, value: val, label: `${pick.tag}:${pick.label}` };
      } else {
        const isDbl = rng() < 0.3;
        spec = {
          step,
          action: isDbl ? "dblclick" : "click",
          targetIdx: pick.idx,
          label: `${pick.tag}:${pick.label}`,
        };
      }
    }

    trace.push(spec);
    try {
      await performStep(page, spec);
    } catch {
      // Element may have detached/navigated between discovery and action; continue checking invariants.
    }

    const violation = await checkInvariants(page, vp, tracking);
    if (violation) {
      const pngPath = path.join(outDir, `failure-${vp.name}-step-${step}.png`);
      await page.screenshot({ path: pngPath, animations: "disabled" }).catch(() => {});
      await context.close();
      return {
        viewport: vp.name,
        trace,
        violation: { step, ...violation, screenshot: pngPath },
      };
    }
  }

  await context.close();
  return { viewport: vp.name, trace, violation: null };
}

async function replayFailure(browser, vp, trace) {
  const context = await browser.newContext({
    viewport: { width: vp.width, height: vp.height },
    hasTouch: vp.hasTouch,
  });
  const page = await context.newPage();
  const tracking = attachTrackers(page);
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    await page.waitForTimeout(150);
    let violation = await checkInvariants(page, vp, tracking);
    if (violation) return true;
    for (const spec of trace) {
      await performStep(page, spec).catch(() => {});
      violation = await checkInvariants(page, vp, tracking);
      if (violation) return true;
    }
    return false;
  } finally {
    await context.close();
  }
}

async function main() {
  let browser;
  try {
    browser = await chromium.launch({ headless: true });
  } catch (err) {
    console.error(`Failed to launch Chromium: ${err.message}`);
    process.exit(2);
  }

  const rng = mulberry32(seed);
  const report = {
    url,
    seed,
    steps_per_viewport: maxSteps,
    checked_at: new Date().toISOString(),
    viewports: [],
    status: "ok",
    reproduced: null,
    flaky_warning: false,
    replay_command: `node scripts/browser/explore.mjs "${url}" --seed ${seed} --steps ${maxSteps} --out "${outDir}"`,
  };

  try {
    for (const vp of VIEWPORTS) {
      const res = await exploreViewport(browser, vp, rng);
      if (res.infraError) {
        report.status = "blocked";
        report.error = res.infraError;
        fs.writeFileSync(path.join(outDir, "latest.json"), JSON.stringify(report, null, 2));
        console.error(`BLOCKED ${res.infraError}`);
        process.exitCode = 2;
        return;
      }
      report.viewports.push({
        viewport: vp.name,
        steps_executed: res.trace.length,
        violation: res.violation,
        trace: res.trace,
      });
      if (res.violation) {
        let reproduced = true;
        if (!noReplay) {
          reproduced = await replayFailure(browser, vp, res.trace);
        }
        report.reproduced = reproduced;
        if (reproduced) {
          report.status = "fail";
          fs.writeFileSync(path.join(outDir, "latest.json"), JSON.stringify(report, null, 2));
          console.error(
            `FAIL [${vp.name}] step ${res.violation.step} (${res.violation.invariant}): ${res.violation.detail}\n` +
            `Replay: ${report.replay_command}`
          );
          process.exitCode = 1;
          return;
        }
        report.flaky_warning = true;
        console.warn(`WARN [${vp.name}] transient failure at step ${res.violation.step} did not reproduce on replay.`);
      }
    }
    fs.writeFileSync(path.join(outDir, "latest.json"), JSON.stringify(report, null, 2));
    const totalSteps = report.viewports.reduce((acc, v) => acc + v.steps_executed, 0);
    console.log(`EXPLORE OK (seed=${seed}, total_steps=${totalSteps}, flaky_warning=${report.flaky_warning})`);
  } finally {
    await browser.close();
  }
}

await main();
