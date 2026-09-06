export type DashboardNavItem = {
  label: string;
  href: string;
  description: string;
};

export const dashboardNavItems: DashboardNavItem[] = [
  {
    label: "Upload Scripts",
    href: "/dashboard/upload-scripts",
    description: "Ingest past scripts and content assets.",
  },
  {
    label: "Creator DNA",
    href: "/dashboard/creator-dna",
    description: "Analyze voice, tone, and style signatures.",
  },
  {
    label: "Idea Lab",
    href: "/dashboard/idea-lab",
    description: "Discover high-upside content opportunities.",
  },
  {
    label: "Script Studio",
    href: "/dashboard/script-studio",
    description: "Generate scripts in your creator voice.",
  },
  {
    label: "Content Library",
    href: "/dashboard/library",
    description: "Browse drafts, ready-to-record scripts, and saved ideas.",
  },
  {
    label: "Agent Control Center",
    href: "/dashboard/agents",
    description: "Orchestrate autonomous AI workflows and monitor agents.",
  },
  {
    label: "Autonomous Runtime",
    href: "/dashboard/agents/autonomous",
    description: "Goal-driven multi-agent pipelines with live revision loops.",
  },
  {
    label: "Execution Analytics",
    href: "/dashboard/agents/analytics",
    description: "Scorecards, memory health, cost and reliability insights.",
  },
  {
    label: "Settings",
    href: "/dashboard/settings",
    description: "Manage workspace and profile preferences.",
  },
];
