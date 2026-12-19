import { useCallback, useEffect, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";
import { Search, UserPlus } from "lucide-react";
import { api } from "../api/index.js";
import TopBar from "../components/TopBar.jsx";
import UserAvatar from "../components/UserAvatar.jsx";
import { useUser } from "../context/index.js";
import { isAdmin, landingPath } from "../lib/access.js";
import "./admin.css";

const EMPTY_FORM = { email: "", name: "" };

function initialsOf(name, email) {
  const parts = (name || email || "?").trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return (parts[0] || "?").slice(0, 2).toUpperCase();
}

function AddUserForm({ onCreated }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.admin.createUser({
        email: form.email,
        name: form.name,
        modules: [],
        module_models: {},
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
      <p className="profile-note">New users start with no access (default deny).</p>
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
      <div className="admin-add-foot">
        <span className="admin-preview">No modules or models until you grant them.</span>
        <button type="submit" className="btn-primary" disabled={busy || !form.email.trim()}>
          {busy ? "Adding…" : "Add user"}
        </button>
      </div>
      {error ? <p className="admin-error" role="alert">{error}</p> : null}
    </form>
  );
}

export default function Admin() {
  const { user, refreshUser } = useUser();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [selectedModuleId, setSelectedModuleId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState("");
  const allowed = isAdmin(user);

  const load = useCallback(() => {
    api.admin.users()
      .then((d) => {
        setData(d);
        setError("");
        setSelectedId((prev) => {
          if (prev && d.users.some((u) => u.id === prev)) return prev;
          return d.me || d.users[0]?.id || null;
        });
        setSelectedModuleId((prev) => {
          const modules = d.modules || [];
          if (prev && modules.some((m) => m.id === prev)) return prev;
          const active = modules.find((m) => m.is_active) || modules[0];
          return active?.id || null;
        });
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (allowed) load();
  }, [allowed, load]);

  const users = useMemo(() => {
    const all = data?.users || [];
    const needle = q.trim().toLowerCase();
    if (!needle) return all;
    return all.filter(
      (u) => u.email.includes(needle) || (u.name || "").toLowerCase().includes(needle),
    );
  }, [data, q]);

  const selected = useMemo(
    () => (data?.users || []).find((u) => u.id === selectedId) || null,
    [data, selectedId],
  );

  const modules = data?.modules || [];
  const models = data?.models || [];
  const moduleModels = data?.module_models || {};
  const selectedModule = modules.find((m) => m.id === selectedModuleId) || null;

  const userModuleSet = useMemo(
    () => new Set(selected?.modules || []),
    [selected],
  );
  const userModelSet = useMemo(
    () => new Set((selected?.module_models || {})[selectedModuleId] || []),
    [selected, selectedModuleId],
  );
  const moduleAllowSet = useMemo(
    () => new Set(moduleModels[selectedModuleId] || []),
    [moduleModels, selectedModuleId],
  );

  const accessibleCount = selected?.modules?.length || 0;
  const permittedInModule = (selected?.module_models || {})[selectedModuleId]?.length || 0;

  if (!allowed) return <Navigate to="/" replace />;

  const backTo = landingPath(user);

  function replaceUser(saved) {
    setData((d) => ({
      ...d,
      users: d.users.map((u) => (u.id === saved.id ? saved : u)),
    }));
  }

  async function persistUser(patch) {
    if (!selected) return;
    setBusy(true);
    setSaveError("");
    try {
      const saved = await api.admin.updateUser(selected.id, patch);
      replaceUser(saved);
      if (selected.id === data.me) await refreshUser();
    } catch (err) {
      setSaveError(err.message);
      load();
    } finally {
      setBusy(false);
    }
  }

  async function toggleModule(moduleId, granted) {
    if (!selected) return;
    const nextModules = granted
      ? [...new Set([...(selected.modules || []), moduleId])]
      : (selected.modules || []).filter((id) => id !== moduleId);
    const nextModels = { ...(selected.module_models || {}) };
    if (!granted) delete nextModels[moduleId];
    await persistUser({ modules: nextModules, module_models: nextModels });
  }

  async function toggleModuleModel(modelId, allowedForModule) {
    if (!selectedModuleId) return;
    setBusy(true);
    setSaveError("");
    try {
      const current = new Set(moduleModels[selectedModuleId] || []);
      if (allowedForModule) current.add(modelId);
      else current.delete(modelId);
      const result = await api.admin.setModuleModels(selectedModuleId, [...current].sort());
      setData((d) => ({
        ...d,
        module_models: {
          ...d.module_models,
          [selectedModuleId]: result.model_ids,
        },
        users: d.users.map((u) => {
          const um = { ...(u.module_models || {}) };
          if (um[selectedModuleId]) {
            um[selectedModuleId] = um[selectedModuleId].filter((id) => current.has(id));
            if (!um[selectedModuleId].length) delete um[selectedModuleId];
          }
          return { ...u, module_models: um };
        }),
      }));
    } catch (err) {
      setSaveError(err.message);
      load();
    } finally {
      setBusy(false);
    }
  }

  async function toggleUserModel(modelId, granted) {
    if (!selected || !selectedModuleId) return;
    if (!userModuleSet.has(selectedModuleId)) return;
    if (!moduleAllowSet.has(modelId) && granted) return;
    const nextModels = { ...(selected.module_models || {}) };
    const set = new Set(nextModels[selectedModuleId] || []);
    if (granted) set.add(modelId);
    else set.delete(modelId);
    if (set.size) nextModels[selectedModuleId] = [...set].sort();
    else delete nextModels[selectedModuleId];
    await persistUser({
      modules: selected.modules || [],
      module_models: nextModels,
    });
  }

  function addRow(created) {
    setData((d) => ({
      ...d,
      users: [...d.users, created].sort((a, b) =>
        (a.name || "").localeCompare(b.name || ""),
      ),
    }));
    setSelectedId(created.id);
  }

  const llmModels = models.filter((m) => m.model_type === "llm");

  return (
    <div className="page hub admin-page">
      <TopBar
        user={user}
        homeTo={backTo}
        crumbs={[{ label: "Diggi Hub", to: backTo }, { label: "Admin" }]}
      />

      <main className="hub-main admin-main">
        <header className="admin-head">
          <h1>Access management</h1>
          <p className="profile-note">
            YAML registers modules and models. This console controls who can use them.
            Default deny — grants are explicit.
          </p>
        </header>

        {error ? (
          <div className="banner-error" role="alert">
            <strong>Couldn&apos;t load access data.</strong> {error}
          </div>
        ) : null}

        {data ? <AddUserForm onCreated={addRow} /> : null}

        <section className="profile-card admin-access" aria-label="Access management">
          <div className="admin-users-head">
            <h2>Select user</h2>
            <label className="search admin-search">
              <Search size={16} strokeWidth={2} aria-hidden="true" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Find by name or email"
                aria-label="Find users"
              />
            </label>
          </div>

          {!data && !error ? <div className="tile skeleton admin-skeleton" /> : null}

          {data ? (
            <>
              <div className="admin-user-picker" role="listbox" aria-label="Users">
                {users.map((row) => {
                  const active = row.id === selectedId;
                  const avatarUser =
                    row.id === data.me
                      ? user
                      : { initials: initialsOf(row.name, row.email) };
                  return (
                    <button
                      key={row.id}
                      type="button"
                      role="option"
                      aria-selected={active}
                      className={"admin-user-chip" + (active ? " is-selected" : "")}
                      onClick={() => setSelectedId(row.id)}
                    >
                      <UserAvatar user={avatarUser} size={28} />
                      <span className="admin-user-meta">
                        <strong>
                          {row.name}
                          {row.id === data.me ? <span className="profile-pill">You</span> : null}
                          {row.is_admin ? <span className="profile-pill">Admin</span> : null}
                        </strong>
                        <small>{row.email}</small>
                      </span>
                    </button>
                  );
                })}
                {users.length === 0 ? (
                  <p className="admin-empty">No users match “{q}”.</p>
                ) : null}
              </div>

              {selected ? (
                <div className={"admin-access-grid" + (busy ? " is-busy" : "")}>
                  <div className="admin-panel">
                    <h3>Module access</h3>
                    <ul className="admin-module-list">
                      {modules.map((m) => {
                        const granted = userModuleSet.has(m.id);
                        return (
                          <li key={m.id}>
                            <button
                              type="button"
                              className={
                                "admin-module-card" +
                                (m.id === selectedModuleId ? " is-selected" : "") +
                                (granted ? " is-granted" : "")
                              }
                              onClick={() => setSelectedModuleId(m.id)}
                            >
                              <label
                                className="admin-check"
                                onClick={(e) => e.stopPropagation()}
                              >
                                <input
                                  type="checkbox"
                                  checked={granted}
                                  disabled={busy || !m.is_active}
                                  onChange={(e) => toggleModule(m.id, e.target.checked)}
                                  aria-label={`Module access to ${m.name}`}
                                />
                              </label>
                              <span>
                                <strong>{m.name}</strong>
                                <small>
                                  {m.id}
                                  {m.is_active ? "" : " · inactive"}
                                </small>
                              </span>
                            </button>
                          </li>
                        );
                      })}
                    </ul>
                    <div className="admin-stat">
                      <span className="admin-stat-label">Accessible modules</span>
                      <strong className="admin-stat-value">
                        {accessibleCount} / {modules.filter((m) => m.is_active).length || modules.length}
                      </strong>
                    </div>
                  </div>

                  <div className="admin-panel">
                    <h3>
                      Model permissions
                      {selectedModule ? <span className="profile-pill">{selectedModule.name}</span> : null}
                    </h3>
                    {!selectedModule ? (
                      <p className="profile-note">Select a module.</p>
                    ) : (
                      <>
                        <div className="admin-table-wrap">
                          <table className="admin-table">
                            <thead>
                              <tr>
                                <th scope="col">Model</th>
                                <th scope="col">Module</th>
                                <th scope="col">User</th>
                              </tr>
                            </thead>
                            <tbody>
                              {llmModels.map((model) => {
                                const inModule = moduleAllowSet.has(model.id);
                                const inUser = userModelSet.has(model.id);
                                const userCanToggle =
                                  userModuleSet.has(selectedModuleId) && inModule;
                                return (
                                  <tr key={model.id}>
                                    <th scope="row">
                                      <span className="admin-model-name">{model.name}</span>
                                      {!model.is_active ? (
                                        <small className="admin-muted"> inactive</small>
                                      ) : null}
                                    </th>
                                    <td>
                                      <label className="admin-check admin-check--cell">
                                        <input
                                          type="checkbox"
                                          checked={inModule}
                                          disabled={busy || !model.is_active}
                                          onChange={(e) =>
                                            toggleModuleModel(model.id, e.target.checked)
                                          }
                                          aria-label={`${model.name} allowed in ${selectedModule.name}`}
                                        />
                                      </label>
                                    </td>
                                    <td>
                                      <label className="admin-check admin-check--cell">
                                        <input
                                          type="checkbox"
                                          checked={inUser}
                                          disabled={busy || !userCanToggle || !model.is_active}
                                          onChange={(e) =>
                                            toggleUserModel(model.id, e.target.checked)
                                          }
                                          aria-label={`${model.name} for ${selected.email}`}
                                        />
                                      </label>
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                        <div className="admin-stat">
                          <span className="admin-stat-label">
                            Permitted models in selected module
                          </span>
                          <strong className="admin-stat-value">{permittedInModule}</strong>
                        </div>
                      </>
                    )}
                  </div>
                </div>
              ) : null}

              {saveError ? <p className="admin-error" role="alert">{saveError}</p> : null}
            </>
          ) : null}
        </section>
      </main>
    </div>
  );
}
