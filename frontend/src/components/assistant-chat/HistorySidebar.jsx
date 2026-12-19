import { Icon } from "./icons.jsx";
import IconButton from "./IconButton.jsx";

function ChatItem({ chat, onPick, showProject }) {
  return (
    <button
      type="button"
      className="ax-item ax-chat-item"
      aria-current={chat.current ? "true" : undefined}
      onClick={() => onPick(chat.id)}
    >
      <span className="ax-grow ax-chat-text">
        <span className="ax-clip">{chat.title}</span>
        {showProject && chat.projectName && (
          <span className="ax-chat-project">
            <Icon name="folder" size={11} />
            <span className="ax-clip">{chat.projectName}</span>
          </span>
        )}
      </span>
    </button>
  );
}

// Icon-only rail shown when the sidebar is collapsed. Same edges as the artifacts rail on the right.
function CollapsedSidebar({ handlers, onToggle }) {
  return (
    <aside className="ax-glass ax-side ax-side-rail" aria-label="Chats, collapsed">
      <IconButton label="Show chats" onClick={onToggle}>
        <Icon name="panel" size={19} />
      </IconButton>
      <IconButton label="New chat" className="ax-rail-new" onClick={handlers.onNewChat}>
        <Icon name="plus" />
      </IconButton>
      <IconButton label="Search chats" onClick={onToggle}>
        <Icon name="search" />
      </IconButton>
      <div className="ax-side-rail-foot">
        <IconButton label="Back to cockpit" onClick={handlers.onBackToCockpit}>
          <Icon name="chevronLeft" />
        </IconButton>
      </div>
    </aside>
  );
}

export default function HistorySidebar({ sidebar, handlers, collapsed = false, onToggle = () => {} }) {
  const { projects, recents, query, noMatch } = sidebar;
  if (collapsed) return <CollapsedSidebar handlers={handlers} onToggle={onToggle} />;
  return (
    <aside className="ax-glass ax-side" aria-label="Chats and projects">
      <div className="ax-side-top">
        <button type="button" className="ax-primary ax-new-chat" onClick={handlers.onNewChat}>
          <Icon name="plus" />
          New chat
        </button>
        <label className="ax-search">
          <Icon name="search" />
          <input
            type="search"
            aria-label="Search chat history"
            placeholder="Search history"
            value={query}
            onChange={(e) => handlers.onSearch(e.target.value)}
          />
        </label>
      </div>

      <div className="ax-side-scroll">
        {projects.length > 0 && (
          <>
            <div className="ax-section-head">
              <h2>Projects</h2>
            </div>
            {projects.map((p) => (
              <div key={p.id} className="ax-project">
                <button
                  type="button"
                  className="ax-item"
                  aria-expanded={p.open}
                  onClick={() => handlers.onToggleProject(p.id)}
                >
                  <Icon name="folder" />
                  <span className="ax-grow ax-clip">{p.name}</span>
                  <span className={"ax-chev" + (p.open ? " is-open" : "")} aria-hidden="true">
                    <Icon name="chevronRight" size={14} />
                  </span>
                </button>
                {p.open && (
                  <div className="ax-project-chats">
                    {p.chats.map((c) => (
                      <ChatItem key={c.id} chat={c} onPick={handlers.onSelectChat} />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </>
        )}

        <h2 className="ax-recents-head">Recents</h2>
        {recents.map((g) => (
          <div key={g.when} className="ax-group">
            <h3>{g.when}</h3>
            {g.chats.map((c) => (
              <ChatItem key={c.id} chat={c} onPick={handlers.onSelectChat} showProject />
            ))}
          </div>
        ))}
        {noMatch && <p className="ax-nomatch">No chats match that search.</p>}
      </div>

      <nav className="ax-side-foot" aria-label="Cockpit links">
        <button type="button" className="ax-item" onClick={handlers.onBackToCockpit}>
          <Icon name="chevronLeft" />
          Back to cockpit
        </button>
      </nav>
    </aside>
  );
}
