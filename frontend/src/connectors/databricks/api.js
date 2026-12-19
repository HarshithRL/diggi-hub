import { get } from "../../api/client.js";

export const CONNECTOR_ID = "databricks";

const ICON_BY_KEY = {
  catalog: "catalog",
  schemas: "schemas",
  tables: "tables",
  functions: "functions",
  volumes: "volumes",
  models: "models",
  metric_views: "metric_views",
  ai_stack: "ai_stack",
  genie: "genie",
  ai_search: "ai-search",
  agents: "agents",
  workforce: "workforce",
  workspace: "workspace",
  pipelines_jobs: "pipelines_jobs",
};

const TABLE_STATUS_LABELS = {
  MANAGED: "Managed",
  EXTERNAL: "External",
  FOREIGN: "Foreign",
  VIEW: "View",
  STREAMING_TABLE: "Streaming",
  METRIC_VIEW: "Metric View",
};

const CATEGORY_CHROME = {
  catalog: {
    title: "Catalog",
    subtitle: "Unity Catalog catalogs you can access.",
    icon: "catalog",
    ctaLabel: "Browse Catalog",
    searchPlaceholder: "Search catalogs...",
    statuses: [],
    columns: [
      { key: "name", label: "Catalog", sortable: true },
      { key: "description", label: "Description", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Type", sortable: false },
    ],
  },
  schemas: {
    title: "Schemas",
    subtitle: "Schemas in the selected catalog.",
    icon: "schemas",
    ctaLabel: "Browse Schema",
    searchPlaceholder: "Search schemas...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    statuses: [],
    columns: [
      { key: "name", label: "Schema", sortable: true },
      { key: "catalogSchema", label: "Catalog", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Status", sortable: false },
    ],
  },
  functions: {
    title: "Functions",
    subtitle: "Functions in the selected catalog and schema.",
    icon: "functions",
    ctaLabel: "Browse Functions",
    searchPlaceholder: "Search functions...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    requireSchema: true,
    statuses: ["Active"],
    columns: [
      { key: "name", label: "Function", sortable: true },
      { key: "catalogSchema", label: "Catalog / Schema", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Status", sortable: false },
    ],
  },
  tables: {
    title: "Tables",
    subtitle: "Tables in the selected catalog and schema.",
    icon: "tables",
    ctaLabel: "Browse Catalog",
    searchPlaceholder: "Search tables...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    requireSchema: true,
    statuses: ["Managed", "External", "Foreign", "View", "Streaming"],
    columns: [
      { key: "name", label: "Table", sortable: true },
      { key: "catalogSchema", label: "Catalog / Schema", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Type", sortable: false },
    ],
  },
  volumes: {
    title: "Volumes",
    subtitle: "Volumes in the selected catalog and schema.",
    icon: "volumes",
    ctaLabel: "Browse Volumes",
    searchPlaceholder: "Search volumes...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    requireSchema: true,
    statuses: ["Managed", "External"],
    columns: [
      { key: "name", label: "Volume", sortable: true },
      { key: "catalogSchema", label: "Catalog / Schema", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Type", sortable: false },
    ],
  },
  models: {
    title: "Models",
    subtitle: "Registered models in the selected catalog and schema.",
    icon: "models",
    ctaLabel: "Browse Models",
    searchPlaceholder: "Search models...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    requireSchema: true,
    statuses: ["Registered"],
    columns: [
      { key: "name", label: "Model", sortable: true },
      { key: "catalogSchema", label: "Catalog / Schema", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Status", sortable: false },
    ],
  },
  metric_views: {
    title: "Metric Views",
    subtitle: "Metric views in the selected catalog and schema.",
    icon: "metric_views",
    ctaLabel: "Browse Metric Views",
    searchPlaceholder: "Search metric views...",
    supportsCatalogFilter: true,
    requireCatalog: true,
    requireSchema: true,
    statuses: ["Metric View"],
    columns: [
      { key: "name", label: "Metric View", sortable: true },
      { key: "catalogSchema", label: "Catalog / Schema", sortable: true },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Type", sortable: false },
    ],
  },
  genie: {
    title: "Genie Agent",
    subtitle: "Genie spaces you own or can use.",
    icon: "genie",
    ctaLabel: "Create Genie Agent",
    searchPlaceholder: "Search Genie Agents...",
    statuses: ["Published", "Draft"],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Description", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Permission", sortable: false },
    ],
  },
  ai_search: {
    title: "AI Search",
    subtitle: "Vector Search endpoints you own or can use.",
    icon: "ai-search",
    ctaLabel: "Create Index",
    searchPlaceholder: "Search AI Search...",
    statuses: ["Online", "Syncing"],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Description", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Permission", sortable: false },
    ],
  },
  agents: {
    title: "Agents",
    subtitle: "Serving endpoints you own or can use.",
    icon: "agents",
    ctaLabel: "Deploy Agent",
    searchPlaceholder: "Search Agents...",
    statuses: ["Online", "Updating"],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Description", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Permission", sortable: false },
    ],
  },
  workspace: {
    title: "Workspace",
    subtitle: "Folders and notebooks in your user workspace.",
    icon: "workspace",
    ctaLabel: "New Notebook",
    searchPlaceholder: "Search workspace...",
    supportsFolderFilter: true,
    statuses: ["Folder", "Notebook"],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Path", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Type", sortable: false },
    ],
  },
  pipelines_jobs: {
    title: "Pipelines & Jobs",
    subtitle: "Lakeflow pipelines and jobs you own or can run.",
    icon: "pipelines_jobs",
    ctaLabel: "New Job",
    searchPlaceholder: "Search pipelines & jobs...",
    statuses: [],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Type", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Permission", sortable: false },
    ],
  },
};

let overviewCache = null;
let overviewPromise = null;

function initials(name) {
  const parts = String(name || "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return "?";
}

function friendlyStatus(raw, type) {
  const value = String(raw || "").trim();
  if (!value) {
    if (type === "folder") return "Folder";
    if (type === "notebook") return "Notebook";
    if (type === "metric_view") return "Metric View";
    return "—";
  }
  const upper = value.toUpperCase();
  if (TABLE_STATUS_LABELS[upper]) return TABLE_STATUS_LABELS[upper];
  if (upper === "FOLDER") return "Folder";
  if (upper === "NOTEBOOK" || upper === "ACTIVE") {
    return type === "notebook" || upper === "NOTEBOOK" ? "Notebook" : value;
  }
  return value;
}

function itemToRow(item) {
  const meta = item.metadata || {};
  const ownerName = meta.owner || "";
  const permission = meta.permission || "";
  const statusRaw = permission || meta.status || meta.state || "";
  return {
    id: item.id,
    name: item.name,
    description: meta.description || item.type || "",
    owner: initials(ownerName),
    ownerName: ownerName || "—",
    lastModified: meta.last_modified || "—",
    status: friendlyStatus(statusRaw, item.type),
    catalog: meta.catalog_name || "",
    schema: meta.schema_name || "",
    catalogSchema: meta.catalog_schema || meta.catalog_name || "",
    path: meta.path || "",
    folderPath: meta.folder_path || "",
    url: item.url || null,
    type: item.type,
  };
}

function assetsTreeToNav(assets) {
  if (!assets || typeof assets !== "object") return [];
  const keys = Array.isArray(assets.order)
    ? assets.order
    : Object.keys(assets).filter((k) => k !== "order");
  return keys
    .map((key) => {
      const node = assets[key];
      if (!node || typeof node !== "object") return null;
      const children = node.children ? assetsTreeToNav(node.children) : null;
      const hasChildren = children && children.length > 0;
      if (hasChildren) {
        return {
          id: key,
          label: node.label,
          isGroup: true,
          defaultOpen: true,
          children,
        };
      }
      return {
        id: key,
        label: node.label,
        icon: ICON_BY_KEY[key] || "databricks",
      };
    })
    .filter(Boolean);
}

async function fetchOverview(force = false) {
  if (!force && overviewCache) return overviewCache;
  if (!force && overviewPromise) return overviewPromise;
  overviewPromise = get("/connectors/databricks")
    .then((data) => {
      overviewCache = data;
      overviewPromise = null;
      return data;
    })
    .catch((err) => {
      overviewPromise = null;
      throw err;
    });
  return overviewPromise;
}

function mapWorkspace(ws) {
  if (!ws) {
    return {
      name: "—",
      url: "",
      workspaceId: "",
      cloudProvider: "",
      authentication: "",
      signedInUser: "",
      groups: [],
      status: "error",
    };
  }
  const groups = Array.isArray(ws.groups)
    ? ws.groups
        .map((g) => ({
          id: String(g?.id || g?.value || g?.name || "").trim(),
          name: String(g?.name || g?.display || g?.id || "").trim(),
        }))
        .filter((g) => g.name)
    : [];
  return {
    name: ws.name || "—",
    url: ws.host || ws.url || "",
    workspaceId: ws.workspace_id || ws.workspaceId || "",
    cloudProvider: ws.cloud_provider || ws.cloudProvider || "",
    authentication: ws.authentication || "Databricks user identity",
    signedInUser: ws.signed_in_user || ws.email || ws.signedInUser || "",
    groups,
    status: ws.status || "ok",
  };
}

export async function getWorkspaceDetails() {
  const overview = await fetchOverview();
  return mapWorkspace(overview.workspace);
}

export async function getAssetNav() {
  const overview = await fetchOverview();
  return assetsTreeToNav(overview.assets || {});
}

async function fetchAssetPage(categoryKey, params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v != null && String(v).trim() !== "" && v !== "all") qs.set(k, String(v));
  });
  const suffix = qs.toString() ? `?${qs}` : "";
  return get(`/connectors/databricks/assets/${encodeURIComponent(categoryKey)}${suffix}`);
}

function extractItems(payload, categoryKey) {
  const entry = payload?.assets?.[categoryKey];
  if (!entry) return { status: "error", items: [], error: "Unexpected response." };
  return entry;
}

export async function getCatalogs() {
  const payload = await fetchAssetPage("catalog");
  const entry = extractItems(payload, "catalog");
  return (entry.items || []).map((item) => ({
    name: item.name,
    schemas: [],
  }));
}

export async function getSchemasForCatalog(catalogName) {
  if (!catalogName || catalogName === "all") return [];
  const payload = await fetchAssetPage("schemas", {
    catalog_name: catalogName,
    page_size: 100,
  });
  const entry = extractItems(payload, "schemas");
  return (entry.items || []).map((i) => i.name);
}

function filterRows(rows, { query = "", status = "all" } = {}) {
  const q = query.trim().toLowerCase();
  return rows.filter((row) => {
    if (status !== "all" && String(row.status).toLowerCase() !== String(status).toLowerCase()) {
      return false;
    }
    if (!q) return true;
    return (
      row.name.toLowerCase().includes(q) ||
      (row.description || "").toLowerCase().includes(q) ||
      (row.catalogSchema || "").toLowerCase().includes(q) ||
      (row.path || "").toLowerCase().includes(q) ||
      (row.ownerName || "").toLowerCase().includes(q)
    );
  });
}

function emptyChrome(chrome, message) {
  return {
    ...chrome,
    status: "empty",
    error: null,
    notice: message,
    rows: [],
    folderOptions: [],
  };
}

export async function getCategoryAssets(
  categoryKey,
  { query = "", catalog = "all", schema = "all", folder = "home", status = "all" } = {},
) {
  const key = categoryKey;
  const chrome = CATEGORY_CHROME[key] || {
    title: categoryKey,
    subtitle: "",
    icon: ICON_BY_KEY[key] || "databricks",
    ctaLabel: "Create",
    searchPlaceholder: "Search...",
    statuses: [],
    columns: [
      { key: "name", label: "Name", sortable: true },
      { key: "description", label: "Description", sortable: false },
      { key: "owner", label: "Owner", sortable: false },
      { key: "status", label: "Status", sortable: false },
    ],
  };

  if (chrome.requireCatalog && catalog === "all") {
    return emptyChrome(
      chrome,
      chrome.requireSchema
        ? "Select a catalog and schema to load assets."
        : "Select a catalog to load schemas.",
    );
  }
  if (chrome.requireSchema && schema === "all") {
    return emptyChrome(chrome, "Select a schema to load assets.");
  }

  const params = { page_size: 50 };
  if (catalog !== "all") params.catalog_name = catalog;
  if (schema !== "all") params.schema_name = schema;
  if (chrome.supportsFolderFilter && folder && folder !== "home" && folder !== "all") {
    params.folder_path = folder;
  }

  let items = [];
  let loadStatus = "ok";
  let error = null;

  try {
    const payload = await fetchAssetPage(key, params);
    const entry = extractItems(payload, key);
    loadStatus = entry.status || "ok";
    error = entry.error || null;
    items = (entry.items || []).map(itemToRow);
  } catch (err) {
    loadStatus = "error";
    error = err?.message || "Could not load assets.";
    items = [];
  }

  const folderOptions = chrome.supportsFolderFilter
    ? items
        .filter((row) => row.type === "folder")
        .map((row) => ({ path: row.path || row.id, name: row.name }))
    : [];

  return {
    ...chrome,
    status: loadStatus,
    error,
    notice: null,
    rows: filterRows(items, { query, status }),
    folderOptions,
  };
}

export async function createAssetPreview(categoryKey, payload = {}) {
  const chrome = CATEGORY_CHROME[categoryKey];
  return {
    ok: true,
    mock: true,
    message: `Read-only connector: "${chrome?.ctaLabel || "Create"}" is not available yet.`,
    payload,
  };
}

export function __resetOverviewCache() {
  overviewCache = null;
  overviewPromise = null;
}
