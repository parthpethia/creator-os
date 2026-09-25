export type DashboardNavItem = {
  label: string;
  href: string;
  description: string;
  badge?: string;
  isSpecial?: boolean;
};

export const dashboardNavItems: DashboardNavItem[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    description: "Next best moves and creator intelligence overview.",
  },
  {
    label: "Creator DNA",
    href: "/dashboard/creator-dna",
    description: "Voice signatures, brand rules, and audience resonance.",
  },
  {
    label: "Idea Lab",
    href: "/dashboard/idea-lab",
    description: "Discover high-upside content opportunities.",
  },
  {
    label: "Script Studio",
    href: "/dashboard/script-studio",
    description: "Interactive script editor with AI auditor & prompter.",
  },
  {
    label: "Content Library",
    href: "/dashboard/library",
    description: "Drafts, ready-to-record scripts, and repurposing.",
  },
  {
    label: "Performance & Learning",
    href: "/dashboard/performance",
    description: "Attribution analytics and closed-loop strategy learning.",
    badge: "Closed Loop",
  },
  {
    label: "Analytics",
    href: "/dashboard/analytics",
    description: "Real performance data from your connected social accounts.",
    badge: "New",
  },
  {
    label: "Upload Content",
    href: "/dashboard/upload-scripts",
    description: "Ingest past scripts, transcripts, and notes.",
  },
  {
    label: "Sample Workspace",
    href: "/dashboard/demo",
    description: "Explore a clearly labeled fictional creator workspace.",
    badge: "Demo",
    isSpecial: true,
  },
  {
    label: "System Health",
    href: "/dashboard/system-health",
    description: "Founder & engineering infrastructure observability.",
  },
  {
    label: "Settings",
    href: "/dashboard/settings",
    description: "Account, creator niche, and AI provider preferences.",
  },
];
