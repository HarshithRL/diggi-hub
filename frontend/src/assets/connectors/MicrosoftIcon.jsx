/** Microsoft four-square mark. */
export default function MicrosoftIcon({ size = 24, className = "" }) {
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
      <rect width="32" height="32" rx="7" fill="#fff" />
      <rect x="6" y="6" width="9.5" height="9.5" fill="#F25022" />
      <rect x="16.5" y="6" width="9.5" height="9.5" fill="#7FBA00" />
      <rect x="6" y="16.5" width="9.5" height="9.5" fill="#00A4EF" />
      <rect x="16.5" y="16.5" width="9.5" height="9.5" fill="#FFB900" />
    </svg>
  );
}
