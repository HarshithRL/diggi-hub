import { Icon } from "./icons.jsx";

import IconButton from "./IconButton.jsx";

export default function ChatHeader({ title, projectName, demoLabel, onRevealProject, sidebarOpen, onToggleSidebar }) {
  return (
    <header className="ax-header">
      {onToggleSidebar && (
        <IconButton
          label={sidebarOpen ? "Hide chats" : "Show chats"}
          pressed={sidebarOpen}
          onClick={onToggleSidebar}
          className="ax-header-toggle"
        >
          <Icon name="panel" size={19} />
        </IconButton>
      )}
      <div className="ax-crumbs">
        {projectName && (
          <>
            <button
              type="button"
              className="ax-crumb-project"
              onClick={onRevealProject}
              title="Show this project in the sidebar"
            >
              <Icon name="folder" />
              <span className="ax-clip">{projectName}</span>
            </button>
            <span className="ax-muted" aria-hidden="true">
              /
            </span>
          </>
        )}
        <h1 className="ax-clip ax-title">{title}</h1>
      </div>
      <span className="ax-demo-pill">
        <span aria-hidden="true">▲</span> {demoLabel}
      </span>
    </header>
  );
}
