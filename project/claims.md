# Claims ledger

Every number, benchmark, accuracy figure or "works with X" statement in the README, the Devpost/lablab text
or the video narration must have a row here. `python3 scripts/audit_claims.py` runs the evidence.

Kind is one of: `cmd` (command that must exit 0), `file` (path that must exist), `url` (must return 200).

| Claim (exactly as written in public copy) | Evidence | Kind |
|---|---|---|
| 21 unit tests | npm test | cmd |
| TypeScript typecheck passes | npx tsc --noEmit | cmd |
| 6 servers | lib/sample-configs.ts | file |
| 15 servers | lib/preflight.ts | file |
| 30-day probe strips | src/components/ReliabilityStrip.tsx | file |
| 10-second instant demo | evidence/slice/notes.md | file |
| 1.87 s audit on 6 servers | evidence/slice/notes.md | file |
| 36 tool-surface changes on Firecrawl | evaluation/qoder/sample-findings.md | file |
| 6 tool-surface changes on Context7 | evaluation/qoder/sample-findings.md | file |
| 122,664 records indexed and 44,206 live in Wellknown | evaluation/qoder/wellknown-probe.md | file |
| 6 of 8 sample servers resolve and 5 of 8 carry full history | evaluation/qoder/sample-findings.md | file |
| 5 live replacement candidates for weather-history | evaluation/slice-round-1.md | file |
| 100% uptime over 61 checks for Firecrawl and 60 checks for GitHub | evaluation/qoder/sample-findings.md | file |
| Live Vercel deployment returns HTTP 200 | https://mcp-preflight.vercel.app | url |
| Wellknown HTTP API documentation | https://wellknown.network/docs/api | url |
| 6 real-input fixtures pass | evaluation/fixture-results.md | file |
| 16 live browser assertions pass | evaluation/final-round-1.md | file |
| 57% live product footage in 68.7s demo video | evidence/demo-verify/verification.json | file |
