export interface SamplePreset {
  id: string;
  label: string;
  description: string;
  configJson: string;
}

export const SAMPLE_PRESETS: SamplePreset[] = [
  {
    id: 'mixed-6',
    label: 'Mixed stack (6 servers)',
    description: 'Remote + local stdio servers: live drift, auth-gated, unreachable, and unindexed.',
    configJson: JSON.stringify(
      {
        mcpServers: {
          firecrawl: {
            url: 'https://mcp.firecrawl.dev/v2/mcp',
          },
          context7: {
            url: 'https://mcp.context7.com/mcp',
          },
          github: {
            url: 'https://api.githubcopilot.com/mcp',
          },
          notion: {
            url: 'https://mcp.notion.com/mcp',
          },
          'weather-history': {
            url: 'https://weather-history.zovo.one/mcp',
          },
          filesystem: {
            command: 'npx',
            args: ['-y', '@modelcontextprotocol/server-filesystem', '/Users/dev/workspace'],
          },
        },
      },
      null,
      2
    ),
  },
  {
    id: 'remote-drift',
    label: 'Remote drift & dead check (4 servers)',
    description: 'Focused remote-only audit comparing live drifting servers against a dead weather endpoint.',
    configJson: JSON.stringify(
      {
        mcpServers: {
          firecrawl: {
            url: 'https://mcp.firecrawl.dev/v2/mcp',
          },
          context7: {
            url: 'https://mcp.context7.com/mcp',
          },
          stripe: {
            command: 'npx',
            args: ['-y', '@stripe/mcp', '--tools=all'],
          },
          'weather-history': {
            url: 'https://weather-history.zovo.one/mcp',
          },
        },
      },
      null,
      2
    ),
  },
];
