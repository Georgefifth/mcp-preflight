module.exports = [
  {
    name: 'live-audit',
    url: 'https://mcp-preflight.vercel.app',
    session: 'preflight',
    actions: [
      { type: 'waitFor', sel: 'button:has-text("Run preflight check")' },
      { type: 'wait', ms: 600 },
      { type: 'click', sel: 'button:has-text("Run preflight check")' },
      { type: 'waitFor', sel: '.ledger-row' },
      { type: 'wait', ms: 1400 },
    ],
  },
  {
    name: 'live-evidence',
    session: 'preflight',
    actions: [
      { type: 'waitFor', sel: '.ledger-row-wrap:has-text("firecrawl") button:has-text("Inspect evidence")' },
      { type: 'click', sel: '.ledger-row-wrap:has-text("firecrawl") button:has-text("Inspect evidence")' },
      { type: 'waitFor', sel: '.diff-list' },
      { type: 'scrollIntoView', sel: '.diff-list' },
      { type: 'wait', ms: 1600 },
    ],
  },
  {
    name: 'live-replace',
    session: 'preflight',
    actions: [
      { type: 'scrollIntoView', sel: '.ledger-row-wrap:has-text("weather-history")' },
      { type: 'wait', ms: 400 },
      { type: 'click', sel: '.ledger-row-wrap:has-text("weather-history") button:has-text("Find live replacement")' },
      { type: 'waitFor', sel: 'button:has-text("Swap into config")' },
      { type: 'scrollIntoView', sel: 'button:has-text("Swap into config")' },
      { type: 'wait', ms: 700 },
      { type: 'click', sel: 'button:has-text("Swap into config")' },
      { type: 'waitFor', sel: '.swap-notice' },
      { type: 'scrollIntoView', sel: '.swap-notice' },
      { type: 'wait', ms: 1600 },
    ],
  },
  {
    name: 'live-agent-mcp',
    session: 'preflight',
    actions: [
      { type: 'scrollIntoView', sel: '.masthead' },
      { type: 'wait', ms: 400 },
      { type: 'click', sel: 'button:has-text("Connect an agent")' },
      { type: 'waitFor', sel: '.modal-card' },
      { type: 'wait', ms: 1600 },
    ],
  },
];
