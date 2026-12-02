// pages.js - the pages in the sidebar, in groups. The part after "#/" in the
// address picks the page, e.g. http://localhost:8000/#/audit  (no routing library needed).
export const PAGE_GROUPS = [
  {
    label: "Work",
    pages: [
      { id: "queue", label: "Review queue", icon: "inbox" },
      { id: "new", label: "New request", icon: "plus" },
    ],
  },
  {
    label: "Records",
    pages: [
      { id: "refunds", label: "All refunds", icon: "list" },
      { id: "audit", label: "Audit log", icon: "shield" },
      { id: "orders", label: "Orders", icon: "bag" },
    ],
  },
  {
    label: "Help",
    pages: [{ id: "how", label: "How it works", icon: "flow" }],
  },
];

export const PAGES = PAGE_GROUPS.flatMap((group) => group.pages);
