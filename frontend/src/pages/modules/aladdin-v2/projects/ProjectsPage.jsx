import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, FolderKanban, MessageSquare, Plus, Search, Settings2, Trash2 } from "lucide-react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { AssistantChat } from "../../../../components/assistant-chat/index.js";
import PageHead from "../PageHead.jsx";
import { NEW_CHAT_ID, findTurn } from "../assistant-page/assistantReducer.js";
import { chatExists, selectView } from "../assistant-page/assistantSelectors.js";
import { useAssistantStore } from "../assistant-page/useAssistantStore.jsx";
import "./projects.css";

const BASE = "/aladdin-v2";
export const PROJECTS_PATH = `${BASE}/projects`;
export const projectWorkspacePath = (projectId, chatId = NEW_CHAT_ID) =>
  chatId === NEW_CHAT_ID ? `${PROJECTS_PATH}/${projectId}/${NEW_CHAT_ID}` : `${PROJECTS_PATH}/${projectId}/c/${chatId}`;

function copyText(text) {
  try {
    navigator.clipboard?.writeText(text)?.catch?.(() => {});
  } catch {
    // Clipboard unavailable.
  }
}

function formatDate(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  } catch {
    return "";
  }
}

function parseProjectSplat(splat) {
  if (!splat) return { view: "directory" };
  const parts = splat.split("/").filter(Boolean);
  const projectId = parts[0];
  if (parts.length === 1) return { redirect: `${PROJECTS_PATH}/${projectId}/${NEW_CHAT_ID}` };
  if (parts.length === 2 && parts[1] === NEW_CHAT_ID) return { view: "workspace", projectId, chatId: NEW_CHAT_ID };
  if (parts.length === 3 && parts[1] === "c" && parts[2]) {
    return { view: "workspace", projectId, chatId: parts[2] };
  }
  return { redirect: PROJECTS_PATH };
}

function ProjectsDirectory() {
  const navigate = useNavigate();
  const { state, dispatch } = useAssistantStore();
  const [query, setQuery] = useState("");
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");

  const projects = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = state.projects || [];
    if (!q) return list;
    return list.filter(
      (p) => p.name.toLowerCase().includes(q) || (p.description || "").toLowerCase().includes(q),
    );
  }, [state.projects, query]);

  const chatCountByProject = useMemo(() => {
    const counts = {};
    for (const pid of Object.values(state.chatProjects || {})) {
      counts[pid] = (counts[pid] || 0) + 1;
    }
    return counts;
  }, [state.chatProjects]);

  function handleCreate(e) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return;
    const id = `prj_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
    dispatch({ type: "create-project", id, name: trimmed, description, instructions });
    setName("");
    setDescription("");
    setInstructions("");
    setCreating(false);
    navigate(projectWorkspacePath(id));
  }

  return (
    <div className="cd-page av2-proj-page">
      <PageHead
        title="Projects"
        division="Aladdin V2"
        plant="Standalone project workspaces"
        period={`${(state.projects || []).length} ${(state.projects || []).length === 1 ? "project" : "projects"}`}
      >
        <button type="button" className="av2-proj-btn is-primary" onClick={() => setCreating((v) => !v)}>
          <Plus size={16} strokeWidth={2} aria-hidden="true" />
          New project
        </button>
      </PageHead>

      <div className="av2-proj-toolbar">
        <label className="av2-proj-search">
          <Search size={15} strokeWidth={1.8} aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter projects..."
            aria-label="Filter projects"
          />
        </label>
      </div>

      {creating ? (
        <form className="av2-proj-form" onSubmit={handleCreate}>
          <h2>Create a project workspace</h2>
          <div className="av2-proj-field">
            <label htmlFor="av2-proj-name">Project name</label>
            <input
              id="av2-proj-name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Q4 Scrap Reduction — Delfzijl"
            />
          </div>
          <div className="av2-proj-field">
            <label htmlFor="av2-proj-desc">Description (optional)</label>
            <input
              id="av2-proj-desc"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short summary of what this workspace tracks"
            />
          </div>
          <div className="av2-proj-field">
            <label htmlFor="av2-proj-inst">Workspace instructions (optional)</label>
            <textarea
              id="av2-proj-inst"
              rows={3}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Context or guidance sent with chats in this project..."
            />
          </div>
          <div className="av2-proj-form-actions">
            <button type="button" className="av2-proj-btn" onClick={() => setCreating(false)}>
              Cancel
            </button>
            <button type="submit" className="av2-proj-btn is-primary">
              Create & open workspace
            </button>
          </div>
        </form>
      ) : null}

      {projects.length === 0 ? (
        <div className="av2-proj-empty">
          <span className="av2-proj-icon" aria-hidden="true">
            <FolderKanban size={18} strokeWidth={1.8} />
          </span>
          <h3>{query.trim() ? "No matching projects" : "No projects yet"}</h3>
          <p>
            {query.trim()
              ? "Try another search term or create a new project workspace."
              : "Create a project to keep dedicated instructions and scoped assistant conversations in one workspace."}
          </p>
          {!query.trim() && !creating ? (
            <button type="button" className="av2-proj-btn is-primary" onClick={() => setCreating(true)}>
              <Plus size={16} strokeWidth={2} aria-hidden="true" />
              Create first project
            </button>
          ) : null}
        </div>
      ) : (
        <div className="av2-proj-grid">
          {projects.map((p) => {
            const count = chatCountByProject[p.id] || 0;
            return (
              <article key={p.id} className="av2-proj-card">
                <div>
                  <div className="av2-proj-card-head">
                    <div className="av2-proj-card-title">
                      <span className="av2-proj-icon" aria-hidden="true">
                        <FolderKanban size={17} strokeWidth={1.9} />
                      </span>
                      <h3>{p.name}</h3>
                    </div>
                    <button
                      type="button"
                      className="av2-proj-icon-btn"
                      aria-label={`Delete ${p.name}`}
                      title="Delete project"
                      onClick={() => dispatch({ type: "delete-project", projectId: p.id })}
                    >
                      <Trash2 size={15} strokeWidth={1.8} />
                    </button>
                  </div>
                  <p className="av2-proj-card-desc">
                    {p.description || p.instructions || "Standalone project workspace with scoped assistant chat."}
                  </p>
                </div>
                <div className="av2-proj-card-foot">
                  <span>
                    <MessageSquare size={12} strokeWidth={1.9} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                    {count} {count === 1 ? "chat" : "chats"}
                    {p.updatedAt ? ` · Updated ${formatDate(p.updatedAt)}` : ""}
                  </span>
                  <Link className="av2-proj-btn" to={projectWorkspacePath(p.id)}>
                    Open workspace
                  </Link>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}

function ProjectWorkspace({ projectId, chatId }) {
  const navigate = useNavigate();
  const { state, dispatch, ensureConversationLoaded, sendMessage, retryTurn, stopTurn } = useAssistantStore();
  const project = (state.projects || []).find((p) => p.id === projectId) || null;
  const known = chatExists(state, chatId);

  const [editing, setEditing] = useState(false);
  const [draftName, setDraftName] = useState(project?.name || "");
  const [draftDesc, setDraftDesc] = useState(project?.description || "");
  const [draftInst, setDraftInst] = useState(project?.instructions || "");

  useEffect(() => {
    if (project) {
      setDraftName(project.name);
      setDraftDesc(project.description || "");
      setDraftInst(project.instructions || "");
    }
  }, [project]);

  useEffect(() => {
    if (project && known) {
      dispatch({ type: "reset-transient", chatId });
      ensureConversationLoaded(chatId);
    }
  }, [project, chatId, known, dispatch, ensureConversationLoaded]);

  const view = useMemo(
    () => (project && known ? selectView(state, chatId, { projectId }) : null),
    [project, known, state, chatId, projectId],
  );

  const handlers = useMemo(() => {
    if (!project || !known || !view) return null;
    const selected = view.conversation.artifacts.find((a) => a.id === view.selectedArtifactId);

    const handleSend = (text) => {
      sendMessage({
        chatId,
        text,
        projectId,
        onConversationCreated: (realId) => navigate(projectWorkspacePath(projectId, realId), { replace: true }),
      });
    };

    return {
      onNewChat: () => {
        dispatch({ type: "new-chat" });
        navigate(projectWorkspacePath(projectId));
      },
      onSearch: (query) => dispatch({ type: "search", query }),
      onSidebarPref: (value) => dispatch({ type: "sidebar-pref", value }),
      onToggleProject: (pid) => dispatch({ type: "toggle-project", projectId: pid }),
      onSelectChat: (id) => navigate(projectWorkspacePath(projectId, id)),
      onRevealProject: () => navigate(PROJECTS_PATH),
      onBackToCockpit: () => navigate(PROJECTS_PATH),
      onToggleThought: (turnId) => dispatch({ type: "toggle-thought", turnId }),
      onCopyTurn: (turnId) => {
        const turn = findTurn(state, turnId);
        if (turn) copyText(turn.paragraphs.join("\n\n"));
        dispatch({ type: "copy-turn", turnId });
      },
      onFeedback: (turnId, value) => dispatch({ type: "feedback", turnId, value }),
      onReason: (turnId, reason) => dispatch({ type: "reason", turnId, reason }),
      onRetry: (turnId) => retryTurn({ chatId, turnId }),
      onVersion: () => {},
      onSelectArtifact: (artifactId) => dispatch({ type: "select-artifact", artifactId }),
      onToggleArtifacts: () => dispatch({ type: "toggle-artifacts" }),
      onCopyArtifact: () => {
        if (selected) copyText(selected.data.text);
        dispatch({ type: "copy-artifact" });
      },
      onArtifactView: (artifactView) => dispatch({ type: "artifact-view", view: artifactView }),
      onToggleProjectMenu: () => {},
      onPickProject: () => {},
      onToggleModelMenu: () => dispatch({ type: "toggle-model-menu" }),
      onPickModel: (modelId) => dispatch({ type: "pick-model", modelId }),
      onSend: handleSend,
      onSuggestion: handleSend,
      onStop: stopTurn,
    };
  }, [project, known, view, state, chatId, projectId, dispatch, navigate, sendMessage, retryTurn, stopTurn]);

  if (!project) return <Navigate to={PROJECTS_PATH} replace />;
  if (!known) return <Navigate to={projectWorkspacePath(projectId)} replace />;

  function saveSettings(e) {
    e.preventDefault();
    dispatch({
      type: "update-project",
      projectId,
      patch: { name: draftName, description: draftDesc, instructions: draftInst },
    });
    setEditing(false);
  }

  return (
    <div className="av2-ws">
      <div className="av2-ws-bar">
        <div className="av2-ws-left">
          <Link to={PROJECTS_PATH} className="av2-proj-btn">
            <ArrowLeft size={15} strokeWidth={1.9} aria-hidden="true" />
            Projects
          </Link>
          <div>
            <h1 className="av2-ws-title">{project.name}</h1>
            {project.description ? <p className="av2-ws-sub">{project.description}</p> : null}
          </div>
        </div>
        <div className="av2-ws-actions">
          <button type="button" className="av2-proj-btn" onClick={() => setEditing((v) => !v)}>
            <Settings2 size={15} strokeWidth={1.8} aria-hidden="true" />
            Project settings
          </button>
          <button
            type="button"
            className="av2-proj-btn is-primary"
            onClick={() => {
              dispatch({ type: "new-chat" });
              navigate(projectWorkspacePath(projectId));
            }}
          >
            <Plus size={15} strokeWidth={2} aria-hidden="true" />
            New chat
          </button>
        </div>
      </div>

      {editing ? (
        <form className="av2-proj-form" onSubmit={saveSettings}>
          <h2>Project settings & instructions</h2>
          <div className="av2-proj-field">
            <label htmlFor="av2-ws-name">Project name</label>
            <input id="av2-ws-name" type="text" required value={draftName} onChange={(e) => setDraftName(e.target.value)} />
          </div>
          <div className="av2-proj-field">
            <label htmlFor="av2-ws-desc">Description</label>
            <input id="av2-ws-desc" type="text" value={draftDesc} onChange={(e) => setDraftDesc(e.target.value)} />
          </div>
          <div className="av2-proj-field">
            <label htmlFor="av2-ws-inst">Workspace instructions</label>
            <textarea id="av2-ws-inst" rows={3} value={draftInst} onChange={(e) => setDraftInst(e.target.value)} />
          </div>
          <div className="av2-proj-form-actions">
            <button type="button" className="av2-proj-btn" onClick={() => setEditing(false)}>
              Cancel
            </button>
            <button type="submit" className="av2-proj-btn is-primary">
              Save settings
            </button>
          </div>
        </form>
      ) : null}

      <div className="av2-ws-chat">
        <AssistantChat
          {...view}
          projectSpace={{
            files: state.projectFiles?.[project.id] || [],
            onUpload: (files) => dispatch({ type: "upload-project-files", projectId: project.id, files }),
            onRemove: (fileId) => dispatch({ type: "remove-project-file", projectId: project.id, fileId }),
          }}
          handlers={handlers}
        />
      </div>
    </div>
  );
}

export default function ProjectsPage() {
  const params = useParams();
  const route = parseProjectSplat((params["*"] || "").replace(/\/+$/, ""));
  if (route.redirect) return <Navigate to={route.redirect} replace />;
  if (route.view === "workspace") return <ProjectWorkspace projectId={route.projectId} chatId={route.chatId} />;
  return <ProjectsDirectory />;
}
