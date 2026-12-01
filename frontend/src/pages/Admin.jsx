import { useCallback, useEffect, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";
import { Search, Trash2, UserPlus } from "lucide-react";
import { api } from "../api/index.js";
import TopBar from "../components/TopBar.jsx";
import UserAvatar from "../components/UserAvatar.jsx";
import { useUser } from "../context/index.js";
import { isAdmin, landingFor, landingPath } from "../lib/access.js";
import "./admin.css";

const PERMISSIONS = [
  ["", "No access"],
  ["view", "View"],
  ["edit", "Edit"],
  ["admin", "Admin"],
];

const EMPTY_FORM = { email: "", name: "", hubAccess: false, modules: {} };

function initialsOf(name, email) {
  const parts = (name || email || "?").trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return (parts[0] || "?").slice(0, 2).toUpperCase();
}

function grantedActiveSlugs(grants, modules) {
  return modules.filter((m) => m.is_active && grants[m.slug]).map((m) => m.slug);
}

function LandingBadge({ where, modules }) {
  if (where === "hub") return <span className="admin-landing admin-landing--hub">Hub</span>;
  if (where === "contact_admin") {
    return <span className="admin-landing admin-landing--none" title="Sees “contact your admin”">No access</span>;
  }
  const module = modules.find((m) => m.slug === where);
  return <span className="admin-landing admin-landing--module">{module?.name || where}</span>;
}

function PermissionSelect({ value, onChange, disabled, label }) {
  return (
    <select
      className={"admin-select" + (value ? " is-granted" : "")}
      value={value || ""}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      aria-label={label}
    >
      {PERMISSIONS.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
    </select>
  );
}

function AddUserForm({ modules, onCreated }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const where = landingFor(form.hubAccess, grantedActiveSlugs(form.modules, modules));

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.admin.createUser({
        email: form.email,
        name: form.name,
        hub_access: form.hubAccess,
        modules: form.modules,
      });
      onCreated(created);
      setForm(EMPTY_FORM);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="profile-card admin-add" onSubmit={submit}>
      <h2><UserPlus size={18} strokeWidth={2} aria-hidden="true" /> Add a user</h2>
      <div className="admin-add-grid">
        <label className="admin-field">
          <span>Email</span>
          <input
            type="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="first.last@diggibyte.com"
            autoComplete="off"
          />
        </label>
        <label className="admin-field">
          <span>Name <small>(optional)</small></span>
          <input
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="Taken from the email if empty"
            autoComplete="off"
          />
        </label>
      </div>

      <div className="admin-add-access">
        <label className="admin-check">
          <input
            type="checkbox"
            checked={form.hubAccess}
            onChange={(e) => setForm({ ...form, hubAccess: e.target.checked })}
          />
          Hub access
        </label>
        {modules.map((m) => (
          <label key={m.slug} className="admin-field admin-field--inline">
            <span>{m.name}{m.is_active ? "" : " (inactive)"}</span>
            <PermissionSelect
              value={form.modules[m.slug]}
              label={`${m.name} permission`}
              onChange={(value) => setForm({ ...form, modules: { ...form.modules, [m.slug]: value } })}
            />
          </label>
        ))}
      </div>

      <div className="admin-add-foot">
        <span className="admin-preview">Lands on <LandingBadge where={where} modules={modules} /></span>
        <button type="submit" className="btn-primary" disabled={busy || !form.email.trim()}>
          {busy ? "Adding…" : "Add user"}
        </button>
      </div>
      {error ? <p className="admin-error" role="alert">{error}</p> : null}
    </form>
  );
}

function UserRow({ row, modules, me, meUser, onSave, onDelete }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isMe = row.id === me;

  async function save(patch) {
    setBusy(true);
    setError("");
    try {
      await onSave(row, patch);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    const ok = window.confirm(
      `Remove ${row.email}?\n\nThey lose hub access and every module grant. ` +
      "If they open the app again they come back as a new user with no access.",
    );
    if (!ok) return;
    setBusy(true);
    setError("");
    try {
      await onDelete(row);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  const avatarUser = isMe ? meUser : { initials: initialsOf(row.name, row.email) };

  return (
    <tr className={busy ? "is-busy" : ""}>
      <th scope="row" className="admin-user">
        <UserAvatar user={avatarUser} size={34} />
        <span className="admin-user-meta">
          <strong>
            {row.name}
            {isMe ? <span className="profile-pill">You</span> : null}
          </strong>
          <small>{row.email}</small>
          {error ? <small className="admin-error" role="alert">{error}</small> : null}
        </span>
      </th>
      <td>
        <label className="admin-check admin-check--cell">
          <input
            type="checkbox"
            checked={row.hub_access}
            disabled={busy}
            onChange={(e) => save({ hub_access: e.target.checked })}
            aria-label={`Hub access for ${row.email}`}
          />
        </label>
      </td>
      {modules.map((m) => (
        <td key={m.slug}>
          <PermissionSelect
            value={row.modules[m.slug]}
            disabled={busy}
            label={`${m.name} permission for ${row.email}`}
            onChange={(value) => save({ modules: { ...row.modules, [m.slug]: value } })}
          />
        </td>
      ))}
      <td><LandingBadge where={row.landing} modules={modules} /></td>
      <td className="admin-actions">
        <button
          type="button"
          className="icon-btn"
          onClick={remove}
          disabled={busy || isMe}
          title={isMe ? "You can't remove yourself" : `Remove ${row.email}`}
          aria-label={`Remove ${row.email}`}
        >
          <Trash2 size={16} strokeWidth={2} aria-hidden="true" />
        </button>
      </td>
    </tr>
  );
}

export default function Admin() {
  const { user, refreshUser } = useUser();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const allowed = isAdmin(user);

  const load = useCallback(() => {
    api.admin.users()
      .then((d) => { setData(d); setError(""); })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (allowed) load();
  }, [allowed, load]);

  const users = useMemo(() => {
    const all = data?.users || [];
    const needle = q.trim().toLowerCase();
    if (!needle) return all;
    return all.filter((u) => u.email.includes(needle) || u.name.toLowerCase().includes(needle));
  }, [data, q]);

  if (!allowed) return <Navigate to="/" replace />;

  const modules = data?.modules || [];
  const backTo = landingPath(user);

  function replaceRow(saved) {
    setData((d) => ({ ...d, users: d.users.map((u) => (u.id === saved.id ? saved : u)) }));
  }

  async function saveRow(row, patch) {
    const saved = await api.admin.updateUser(row.id, patch);
    replaceRow(saved);
    if (row.id === data.me) await refreshUser();
  }

  async function deleteRow(row) {
    await api.admin.deleteUser(row.id);
    setData((d) => ({ ...d, users: d.users.filter((u) => u.id !== row.id) }));
  }

  function addRow(created) {
    setData((d) => ({
      ...d,
      users: [...d.users, created].sort((a, b) => a.name.localeCompare(b.name)),
    }));
  }

  return (
    <div className="page hub admin-page">
      <TopBar
        user={user}
        homeTo={backTo}
        crumbs={[{ label: "Diggi Hub", to: backTo }, { label: "Admin" }]}
      />

      <main className="hub-main admin-main">
        <header className="admin-head">
          <h1>Users and access</h1>
          <p className="profile-note">
            Hub access or two or more modules: the user lands on the hub. One module and no hub
            access: they go straight into that module. Neither: they see “contact your admin”.
          </p>
        </header>

        {error ? (
          <div className="banner-error" role="alert"><strong>Couldn't load users.</strong> {error}</div>
        ) : null}

        {data ? <AddUserForm modules={modules} onCreated={addRow} /> : null}

        <section className="profile-card admin-users" aria-label="Users">
          <div className="admin-users-head">
            <h2>Users <span className="profile-pill">{data?.users.length ?? "…"}</span></h2>
            <label className="search admin-search">
              <Search size={16} strokeWidth={2} aria-hidden="true" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find by name or email" aria-label="Find users" />
            </label>
          </div>
          <p className="profile-note">Changes save as soon as you make them.</p>

          {!data && !error ? <div className="tile skeleton admin-skeleton" /> : null}

          {data ? (
            <div className="admin-table-wrap">
              <table className="admin-table">
                <thead>
                  <tr>
                    <th scope="col">User</th>
                    <th scope="col">Hub</th>
                    {modules.map((m) => <th scope="col" key={m.slug}>{m.name}</th>)}
                    <th scope="col">Lands on</th>
                    <th scope="col"><span className="sr-only">Remove</span></th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((row) => (
                    <UserRow
                      key={row.id}
                      row={row}
                      modules={modules}
                      me={data.me}
                      meUser={user}
                      onSave={saveRow}
                      onDelete={deleteRow}
                    />
                  ))}
                  {users.length === 0 ? (
                    <tr><td colSpan={modules.length + 4} className="admin-empty">No users match “{q}”.</td></tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          ) : null}
        </section>
      </main>
    </div>
  );
}
