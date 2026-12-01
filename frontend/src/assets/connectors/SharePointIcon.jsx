/** Microsoft SharePoint mark. */
export default function SharePointIcon({ size = 24, className = "" }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <rect width="32" height="32" rx="7" fill="#1A3B35" />
      <circle cx="21.5" cy="11" r="4.2" fill="#92C353" />
      <circle cx="22.2" cy="20.5" r="5.2" fill="#4FC3C7" />
      <circle cx="12.5" cy="15.5" r="6.2" fill="#03787C" />
      <path
        fill="#fff"
        d="M10.2 18.8c.35-1.9 1.55-3.15 3.35-3.15.55 0 1.05.1 1.45.3-.15.45-.25.95-.25 1.5 0 2.35 1.45 3.9 3.55 3.9.35 0 .7-.05 1-.15-.4 1.55-1.85 2.6-3.7 2.6-2.85 0-4.85-1.95-5.4-4.999Z"
        opacity="0.2"
      />
      <path
        fill="#fff"
        d="M9.6 13.4c0-1.85 1.45-3.2 3.35-3.2 1.35 0 2.4.7 2.9 1.75-.55.45-1 1.05-1.2 1.8-.2-.1-.45-.15-.7-.15-1.05 0-1.75.7-1.75 1.65v.15c-.9-.3-1.6-1.05-1.6-2Z"
      />
      <path
        fill="#fff"
        d="M11.15 18.85c.2-1.35.95-2.25 2.2-2.25.35 0 .65.05.9.2-.05.3-.1.6-.1.95 0 1.7 1 2.8 2.5 2.8.25 0 .5-.05.7-.1-.35 1.15-1.4 1.9-2.75 1.9-2 0-3.4-1.4-3.45-3.5Z"
      />
    </svg>
  );
}
