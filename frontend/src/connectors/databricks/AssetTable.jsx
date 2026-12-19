import { useEffect, useMemo, useState } from "react";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  MoreHorizontal,
  Plus,
  Search,
} from "lucide-react";
import DatabricksAssetIcon from "../../assets/databricks/DatabricksAssetIcon.jsx";
import {
  createAssetPreview,
  getCategoryAssets,
  getSchemasForCatalog,
} from "./api.js";

const PAGE_SIZE = 5;

function statusTone(status) {
  const value = (status || "").toLowerCase();
  if (
    ["published", "online", "succeeded", "running", "active", "champion", "managed", "owner", "can_use", "can_run"].includes(
      value,
    )
  ) {
    return "is-ok";
  }
  if (["updating", "syncing", "staging"].includes(value)) {
    return "is-warn";
  }
  return "is-muted";
}

export function AssetIcon({ name, size = 18 }) {
  return <DatabricksAssetIcon name={name} size={size} />;
}

function cellValue(row, key, category) {
  if (key === "name") return row.name;
  if (key === "description" || key === "catalogSchema") {
    if (category.supportsCatalogFilter && row.catalogSchema && key === "catalogSchema") {
      return row.catalogSchema;
    }
    return row.description;
  }
  if (key === "owner") return row.owner;
  if (key === "lastModified") return row.lastModified;
  if (key === "status") return row.status;
  return row[key] ?? "—";
}

export default function AssetTable({ categoryKey, catalogs = [] }) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [catalogFilter, setCatalogFilter] = useState("all");
  const [schemaFilter, setSchemaFilter] = useState("all");
  const [schemaOptions, setSchemaOptions] = useState([]);
  const [folderFilter, setFolderFilter] = useState("home");
  const [folderOptions, setFolderOptions] = useState([]);
  const [sortBy, setSortBy] = useState({ key: "name", dir: "asc" });
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState("");
  const [category, setCategory] = useState({
    title: "",
    subtitle: "",
    icon: "databricks",
    ctaLabel: "Create",
    searchPlaceholder: "Search...",
    supportsCatalogFilter: false,
    supportsFolderFilter: false,
    requireCatalog: false,
    requireSchema: false,
    statuses: [],
    columns: [],
    rows: [],
    notice: null,
  });

  useEffect(() => {
    setQuery("");
    setStatusFilter("all");
    setCatalogFilter("all");
    setSchemaFilter("all");
    setSchemaOptions([]);
    setFolderFilter("home");
    setFolderOptions([]);
    setPage(1);
    setNotice("");
  }, [categoryKey]);

  useEffect(() => {
    let cancelled = false;
    if (!category.supportsCatalogFilter || catalogFilter === "all") {
      setSchemaOptions([]);
      return undefined;
    }
    getSchemasForCatalog(catalogFilter).then((names) => {
      if (!cancelled) setSchemaOptions(names);
    });
    return () => {
      cancelled = true;
    };
  }, [category.supportsCatalogFilter, catalogFilter]);

  useEffect(() => {
    let cancelled = false;
    getCategoryAssets(categoryKey, {
      query,
      catalog: catalogFilter,
      schema: schemaFilter,
      folder: folderFilter,
      status: statusFilter,
    }).then((data) => {
      if (cancelled) return;
      setCategory(data);
      if (data.supportsFolderFilter) {
        setFolderOptions((prev) => {
          const byPath = new Map();
          for (const opt of prev) {
            if (opt?.path) byPath.set(opt.path, opt);
          }
          for (const opt of data.folderOptions || []) {
            if (opt?.path) byPath.set(opt.path, opt);
          }
          if (folderFilter && folderFilter !== "home") {
            const leaf = folderFilter.split("/").filter(Boolean).pop() || folderFilter;
            byPath.set(folderFilter, { path: folderFilter, name: leaf });
          }
          return Array.from(byPath.values()).sort((a, b) =>
            String(a.path).localeCompare(String(b.path)),
          );
        });
      } else {
        setFolderOptions([]);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [categoryKey, query, catalogFilter, schemaFilter, folderFilter, statusFilter]);

  const filteredRows = useMemo(() => {
    const sorted = [...(category.rows || [])].sort((a, b) => {
      const av = String(a[sortBy.key] || "");
      const bv = String(b[sortBy.key] || "");
      const cmp = av.localeCompare(bv);
      return sortBy.dir === "asc" ? cmp : -cmp;
    });
    return sorted;
  }, [category.rows, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filteredRows.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageRows = filteredRows.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);
  const startIdx = filteredRows.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1;
  const endIdx = Math.min(safePage * PAGE_SIZE, filteredRows.length);
  const emptyMessage =
    category.notice ||
    (category.error
      ? category.error
      : `No matching ${(category.title || "assets").toLowerCase()} found.`);

  function toggleSort(key) {
    setSortBy((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "asc" ? "desc" : "asc" }
        : { key, dir: "asc" },
    );
  }

  return (
    <div className="dbx-asset-panel">
      <div className="dbx-asset-head">
        <div className="dbx-asset-title">
          <span className="dbx-asset-icon">
            <AssetIcon name={category.icon} size={20} />
          </span>
          <div>
            <h3>{category.title}</h3>
            <p>{category.subtitle}</p>
          </div>
        </div>
        <button
          type="button"
          className="btn-primary dbx-cta-btn"
          onClick={async () => {
            const res = await createAssetPreview(categoryKey);
            setNotice(res.message);
          }}
        >
          <Plus size={16} strokeWidth={2.2} aria-hidden="true" />
          {category.ctaLabel}
        </button>
      </div>

      {notice ? (
        <div className="dbx-demo-notice" role="status">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice("")} aria-label="Dismiss notice">
            Dismiss
          </button>
        </div>
      ) : null}

      {category.notice ? (
        <div className="dbx-demo-notice" role="status">
          <span>{category.notice}</span>
        </div>
      ) : null}

      <div className="dbx-toolbar">
        <label className="dbx-search">
          <Search size={16} strokeWidth={1.8} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
            placeholder={category.searchPlaceholder}
            aria-label={category.searchPlaceholder}
          />
        </label>
        {category.supportsCatalogFilter ? (
          <>
            <select
              className="dbx-status-select"
              value={catalogFilter}
              onChange={(e) => {
                setCatalogFilter(e.target.value);
                setSchemaFilter("all");
                setPage(1);
              }}
              aria-label="Filter by catalog"
            >
              <option value="all">Select catalog</option>
              {catalogs.map((cat) => (
                <option key={cat.name} value={cat.name}>
                  {cat.name}
                </option>
              ))}
            </select>
            {category.requireSchema ? (
              <select
                className="dbx-status-select"
                value={schemaFilter}
                onChange={(e) => {
                  setSchemaFilter(e.target.value);
                  setPage(1);
                }}
                aria-label="Filter by schema"
                disabled={catalogFilter === "all"}
              >
                <option value="all">Select schema</option>
                {schemaOptions.map((schema) => (
                  <option key={schema} value={schema}>
                    {schema}
                  </option>
                ))}
              </select>
            ) : null}
          </>
        ) : null}
        {category.supportsFolderFilter ? (
          <select
            className="dbx-status-select"
            value={folderFilter}
            onChange={(e) => {
              setFolderFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by folder"
          >
            <option value="home">Home</option>
            {folderOptions.map((folder) => (
              <option key={folder.path} value={folder.path}>
                {folder.path}
              </option>
            ))}
          </select>
        ) : null}
        {(category.statuses || []).length > 0 ? (
          <select
            className="dbx-status-select"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            aria-label="Filter by status"
          >
            <option value="all">All Status</option>
            {(category.statuses || []).map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
        ) : null}
      </div>

      <div className="dbx-table-wrap">
        <table className="dbx-table">
          <thead>
            <tr>
              {(category.columns || []).map((col) => (
                <th key={col.key}>
                  {col.sortable ? (
                    <button
                      type="button"
                      className={"dbx-sort-btn" + (sortBy.key === col.key ? " is-sorted" : "")}
                      onClick={() => toggleSort(col.key)}
                    >
                      {col.label}
                      <ArrowUpDown size={13} aria-hidden="true" />
                    </button>
                  ) : (
                    col.label
                  )}
                </th>
              ))}
              <th className="dbx-col-actions" aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {pageRows.length === 0 ? (
              <tr>
                <td colSpan={(category.columns || []).length + 1} className="dbx-empty-row">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              pageRows.map((row) => (
                <tr key={row.id}>
                  {(category.columns || []).map((col, idx) => {
                    const value = cellValue(row, col.key, category);
                    if (col.key === "name") {
                      const rowIcon =
                        row.type === "folder"
                          ? "workspace"
                          : row.type === "notebook"
                            ? "notebook"
                            : category.icon;
                      const canOpenFolder =
                        category.supportsFolderFilter && row.type === "folder" && row.path;
                      return (
                        <td key={col.key} className="dbx-cell-name">
                          <span className="dbx-row-icon">
                            <AssetIcon name={rowIcon} size={15} />
                          </span>
                          {canOpenFolder ? (
                            <button
                              type="button"
                              className="dbx-row-title dbx-linkish"
                              title={row.path || row.name}
                              onClick={() => {
                                setFolderFilter(row.path);
                                setPage(1);
                              }}
                            >
                              {row.name}
                            </button>
                          ) : (
                            <span className="dbx-row-title" title={row.name}>
                              {row.name}
                            </span>
                          )}
                        </td>
                      );
                    }
                    if (col.key === "owner") {
                      return (
                        <td key={col.key}>
                          <span className="dbx-owner-chip" title={row.ownerName || row.owner}>
                            {row.owner}
                          </span>
                        </td>
                      );
                    }
                    if (col.key === "status") {
                      return (
                        <td key={col.key}>
                          <span className={`dbx-status-pill ${statusTone(row.status)}`}>
                            <span className="dbx-status-dot" aria-hidden="true" />
                            {row.status}
                          </span>
                        </td>
                      );
                    }
                    if (col.key === "catalogSchema" || (idx === 1 && category.supportsCatalogFilter)) {
                      return (
                        <td key={col.key} className="dbx-cell-desc">
                          <span className="dbx-mono">{value}</span>
                        </td>
                      );
                    }
                    return (
                      <td key={col.key} className={col.key === "description" ? "dbx-cell-desc" : ""}>
                        {value}
                      </td>
                    );
                  })}
                  <td className="dbx-col-actions">
                    <button
                      type="button"
                      className="dbx-row-menu"
                      aria-label={`Actions for ${row.name}`}
                      onClick={() => setNotice(`Selected "${row.name}".`)}
                    >
                      <MoreHorizontal size={16} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="dbx-table-foot">
        <div className="dbx-foot-meta">
          <span>
            Showing {startIdx}–{endIdx} of {filteredRows.length}
          </span>
        </div>
        <div className="dbx-pagination" aria-label="Pagination">
          <button
            type="button"
            className="dbx-page-btn"
            disabled={safePage <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            aria-label="Previous page"
          >
            <ChevronLeft size={15} aria-hidden="true" />
          </button>
          {Array.from({ length: totalPages }, (_, idx) => idx + 1).map((n) => (
            <button
              key={n}
              type="button"
              className={"dbx-page-btn" + (n === safePage ? " is-active" : "")}
              onClick={() => setPage(n)}
            >
              {n}
            </button>
          ))}
          <button
            type="button"
            className="dbx-page-btn"
            disabled={safePage >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            aria-label="Next page"
          >
            <ChevronRight size={15} aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}
