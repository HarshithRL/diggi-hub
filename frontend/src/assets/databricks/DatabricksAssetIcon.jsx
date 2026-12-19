import { DATABRICKS_ICON_URLS } from "./index.js";

/**
 * Renders a Databricks product SVG from frontend/src/assets/databricks.
 */
export default function DatabricksAssetIcon({ name, size = 18, alt = "", className = "" }) {
  const src = DATABRICKS_ICON_URLS[name] || DATABRICKS_ICON_URLS.databricks;
  return (
    <img
      src={src}
      width={size}
      height={size}
      alt={alt}
      className={className}
      draggable={false}
      aria-hidden={alt ? undefined : true}
    />
  );
}
