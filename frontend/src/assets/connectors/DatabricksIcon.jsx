/** Databricks brick mark (brand red). */
export default function DatabricksIcon({ size = 24, className = "" }) {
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
      <rect width="32" height="32" rx="7" fill="#FF3621" />
      <path
        fill="#fff"
        d="M8.2 8.5h15.6v3.4H8.2V8.5Zm2.7 5.1h10.2v3.4H10.9v-3.4Zm2.7 5.1h4.8v3.4h-4.8v-3.4Zm-2.7 5.1h10.2v3.4H10.9v-3.4Z"
      />
    </svg>
  );
}
