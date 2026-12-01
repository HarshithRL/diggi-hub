/** Aladdin UI copy for the home dashboard (single source). */

export const VENDOR_PROPOSAL = "vendor_proposal";

export const FLOWS = {
  [VENDOR_PROPOSAL]: {
    id: VENDOR_PROPOSAL,
    label: "Vendor proposal",
    blurb: "Compare vendor bids against an RFP: requirements, coverage and BAFO.",
    rail: "Diggibyte AI Aladdin",
    pinnedTitle: "Pinned projects",
    tagline: "Projects, vendors and sourcing performance.",
    askTitle: "Ask Aladdin",
    askLabel: "Ask across projects, vendors and purchase orders",
    askPlaceholder: "Ask across projects, vendors, POs",
    askPrompts: [
      "Which open POs are past their promised date?",
      "Shortlist vendors for industrial insulation",
    ],
    cards: {
      attention: "Needs your attention",
      empty: "Nothing blocking. Projects are moving.",
      projects: "Active projects",
      right: "Spend this month",
      rightCategories: "Spend by category",
      rightList: "Top vendors by spend",
    },
    projects: {
      title: "Projects",
      sub: "Manage sourcing projects, workflows and activity.",
      search: "Search projects",
      progress: "Progress",
      newLabel: "New project",
    },
  },
};

export function useFlowConfig() {
  return FLOWS[VENDOR_PROPOSAL];
}
