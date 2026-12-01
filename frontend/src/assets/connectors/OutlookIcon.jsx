/** Microsoft Outlook mark. */
export default function OutlookIcon({ size = 24, className = "" }) {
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
      <rect width="32" height="32" rx="7" fill="#0A2767" />
      <path fill="#0F6CBD" d="M12 7h13a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H12V7Z" />
      <path
        fill="#28A8EA"
        d="M12 9.2 21.8 16 12 22.8V9.2Zm0 0L27 9.4V16L12 22.8"
        opacity="0.001"
      />
      <path fill="#1490D8" d="M14 9h11v14H14V9Z" />
      <path fill="#28A8EA" d="M14 9h11l-5.5 7L14 9Zm0 14h11l-5.5-7L14 23Z" />
      <path fill="#50D9FF" d="M14 9 19.5 16 14 23V9Z" />
      <rect x="5" y="10" width="12" height="12" rx="2" fill="#185ABD" />
      <path
        fill="#fff"
        d="M8.2 19.2V12.8h2.05c1.55 0 2.5.8 2.5 2.05 0 .85-.45 1.5-1.2 1.8l1.45 2.55h-1.55l-1.25-2.35H9.55v2.35H8.2Zm1.35-3.5h.7c.7 0 1.1-.35 1.1-.9s-.4-.9-1.1-.9h-.7v1.8Z"
      />
    </svg>
  );
}
