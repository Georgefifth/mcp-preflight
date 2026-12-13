#!/usr/bin/env node
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const EXPLORE = path.join(HERE, "explore.mjs");

const PAGES = {
  "/ok": `<!doctype html>
<html>
<head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body>
  <main id="app">
    <h1>Packing List</h1>
    <input id="item" aria-label="New item" />
    <button id="add" type="button">Add item</button>
    <button id="clear" type="button">Clear all</button>
    <p id="status">1 item ready</p>
  </main>
  <script>
    let count = 1;
    const status = document.getElementById("status");
    document.getElementById("add").addEventListener("click", () => {
      count += 1;
      status.textContent = count + " items ready";
    });
    document.getElementById("clear").addEventListener("click", () => {
      count = 0;
      status.textContent = "";
    });
  </script>
</body>
</html>`,

  "/bug-dblclick": `<!doctype html>
<html>
<head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body>
  <h1>Double Click Bug</h1>
  <button id="cut" type="button">Cut items</button>
  <p id="count">15 items</p>
  <script>
    document.getElementById("cut").addEventListener("dblclick", () => {
      document.getElementById("count").textContent = String(Number("bad") * 2) + " items";
    });
  </script>
</body>
</html>`,

  "/bug-overflow": `<!doctype html>
<html>
<head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body>
  <h1>Overflow Bug</h1>
  <button id="expand" type="button">Expand</button>
  <div id="slot"></div>
  <script>
    document.getElementById("expand").addEventListener("click", () => {
      const box = document.createElement("div");
      box.style.width = "900px";
      box.textContent = "Wide content";
      document.getElementById("slot").appendChild(box);
    });
  </script>
</body>
</html>`,
};

const server = http.createServer((req, res) => {
  const html = PAGES[req.url];
  if (!html) {
    res.writeHead(404);
    res.end("not found");
    return;
  }
  res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
  res.end(html);
});

await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const { port } = server.address();
const baseUrl = `http://127.0.0.1:${port}`;
const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), "explore-test-"));

function runExplore(route, outName, extra = []) {
  const outDir = path.join(tmpRoot, outName);
  return new Promise((resolve) => {
    const child = spawn(
      "node",
      [EXPLORE, `${baseUrl}${route}`, "--out", outDir, "--seed", "7", "--steps", "18", ...extra],
      { stdio: ["ignore", "pipe", "pipe"] }
    );
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (d) => { stdout += d.toString(); });
    child.stderr.on("data", (d) => { stderr += d.toString(); });
    child.on("close", (code) => {
      resolve({ code: code ?? 1, stdout, stderr, outDir });
    });
  });
}

try {
  // 1. Clean app (including legitimate empty status after "Clear all") passes.
  const okRes = await runExplore("/ok", "ok");
  assert.equal(okRes.code, 0, `/ok should pass: ${okRes.stderr}`);
  const okJson = JSON.parse(fs.readFileSync(path.join(okRes.outDir, "latest.json"), "utf-8"));
  assert.equal(okJson.status, "ok");

  // 2. Double-click NaN bug fails, reproduces on replay, and writes screenshot + latest.json.
  const dblRes = await runExplore("/bug-dblclick", "dbl", ["--steps", "30"]);
  assert.equal(dblRes.code, 1, `/bug-dblclick should fail with exit 1, got ${dblRes.code}`);
  const dblJson = JSON.parse(fs.readFileSync(path.join(dblRes.outDir, "latest.json"), "utf-8"));
  assert.equal(dblJson.status, "fail");
  assert.equal(dblJson.reproduced, true);
  const failedVp = dblJson.viewports.find((v) => v.violation);
  assert.ok(failedVp && failedVp.violation.invariant === "no_error_literals");
  assert.ok(fs.existsSync(failedVp.violation.screenshot), "failure screenshot missing");

  // 3. Mobile 390px horizontal overflow fails.
  const ovRes = await runExplore("/bug-overflow", "ov", ["--steps", "20"]);
  assert.equal(ovRes.code, 1, `/bug-overflow should fail with exit 1, got ${ovRes.code}`);
  const ovJson = JSON.parse(fs.readFileSync(path.join(ovRes.outDir, "latest.json"), "utf-8"));
  assert.equal(ovJson.status, "fail");
  const ovVp = ovJson.viewports.find((v) => v.violation);
  assert.ok(ovVp && ovVp.violation.invariant === "mobile_no_horizontal_overflow");

  console.log("test_explore.mjs: all 3 cases passed.");
} finally {
  server.close();
  fs.rmSync(tmpRoot, { recursive: true, force: true });
}
