/**
 * Define the Starlight sidebar and its coverage-check source.
 *
 * Every active page appears once. Removed implementation guides remain in
 * repository history and the archival branch.
 */
export const documentationSidebar = [
  {
    label: "Getting started",
    items: [
      "getting-started/installation",
      "getting-started/hello-world",
    ],
  },
  {
    label: "Framework foundation",
    items: [
      "foundation",
      "config",
      "architecture",
      "testing",
    ],
  },
  {
    label: "AI",
    items: ["ai/agents", "ai/agents/configuration", "ai/agents/tools"],
  },
  {
    label: "Contributors",
    items: [{ autogenerate: { directory: "development" } }],
  },
];
