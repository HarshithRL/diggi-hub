// The design's 24x24 stroke icons, drawn from its path data.
export const PATHS = {
  plus: "M12 5v14M5 12h14",
  search: "M11 4a7 7 0 100 14 7 7 0 000-14zM20 20l-4-4",
  folder: "M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z",
  chevronRight: "M9 6l6 6-6 6",
  chevronLeft: "M15 6l-6 6 6 6",
  chevronDown: "M6 9l6 6 6-6",
  stop: "M7 7h10v10H7z",
  sparkle: "M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z",
  copy: "M9 9h10a1 1 0 011 1v10a1 1 0 01-1 1H9a1 1 0 01-1-1V10a1 1 0 011-1zM5 15H4a1 1 0 01-1-1V4a1 1 0 011-1h10a1 1 0 011 1v1",
  check: "M5 12.5l4.5 4.5L19 7",
  like: "M7 10v11H4V10zM7 10l4-7a2 2 0 012.6 2.5L12.5 9H19a2 2 0 012 2.4l-1.6 8A2 2 0 0117.4 21H7",
  dislike: "M17 14V3h3v11zM17 14l-4 7a2 2 0 01-2.6-2.5L11.5 15H5a2 2 0 01-2-2.4l1.6-8A2 2 0 016.6 3H17",
  retry: "M20 11a8 8 0 10-2.3 6.3M20 4v7h-7",
  attach: "M20 11l-8.5 8.5a5 5 0 01-7-7L13 4a3.5 3.5 0 015 5l-8.5 8.5a2 2 0 01-3-3L14 7",
  send: "M12 19V5M6 11l6-6 6 6",
  panel: "M5 4h14a2 2 0 012 2v12a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2zM15 4v16",
  download: "M12 4v11M7 11l5 5 5-5M5 20h14",
  link: "M10 13a5 5 0 007.54.54l1.92-1.92a5 5 0 00-7.07-7.07L10.7 6.24M14 11a5 5 0 00-7.54-.54L4.54 12.4a5 5 0 007.07 7.07l1.71-1.71",
  chart: "M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3",
  table: "M4 5h16v14H4zM4 10h16M4 15h16M10 5v14",
  query: "M8 7l-5 5 5 5M16 7l5 5-5 5",
  doc: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
};

export function Icon({ name, size = 17 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={PATHS[name] || PATHS.doc} />
    </svg>
  );
}
