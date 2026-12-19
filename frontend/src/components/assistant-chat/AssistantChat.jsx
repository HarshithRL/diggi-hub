// Layout shell: history sidebar, conversation, and the artifacts panel (or its collapsed rail).
// Props and callbacks are described in contract.js. The handlers object has these callbacks:
//   onNewChat, onSearch(query), onSidebarPref("open"|"closed"|null), onToggleProject(id), onSelectChat(id),
//   onRevealProject, onBackToCockpit, onToggleThought(turnId), onCopyTurn(turnId),
//   onFeedback(turnId, "up"|"down"), onReason(turnId, reason), onRetry(turnId), onVersion(turnId, delta: -1|1),
//   onSelectArtifact(id), onToggleArtifacts, onCopyArtifact, onArtifactView("chart"|"table"),
//   onToggleProjectMenu, onPickProject(id|null), onSend(text), onSuggestion(text).
import { useLayoutEffect, useRef, useState } from "react";
import HistorySidebar from "./HistorySidebar.jsx";
import ChatHeader from "./ChatHeader.jsx";
import MessageList from "./MessageList.jsx";
import Composer from "./Composer.jsx";
import InterruptCard from "./InterruptCard.jsx";
import ArtifactPanel from "./ArtifactPanel.jsx";
import ArtifactRail from "./ArtifactRail.jsx";
import { computeLayout } from "./layout.js";
import "./assistant-chat.css";

// Measures the chat root's own width. The module rail takes space, so viewport breakpoints would mislead.
function useRootWidth(ref) {
  const [width, setWidth] = useState(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const measure = () => setWidth(el.getBoundingClientRect().width);
    measure();
    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", measure);
      return () => window.removeEventListener("resize", measure);
    }
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return width;
}

export default function AssistantChat({
  session,
  conversation,
  sidebar,
  composer,
  selectedArtifactId,
  artifactsOpen,
  artifactView = "chart",
  artifactCopied = false,
  artifactLinkCopied = false,
  sidePref = null,
  demoLabel = "Demo data",
  projectSpace = null,
  handlers,
}) {
  const rootRef = useRef(null);
  const width = useRootWidth(rootRef);
  // Before the first measurement, assume a wide screen so nothing flickers in from a collapsed state.
  const layout = computeLayout(width ?? 1440, sidePref);

  // A manual choice holds until the screen crosses the "wide" breakpoint again.
  const lastDefault = useRef(layout.sideDefaultOpen);
  useLayoutEffect(() => {
    if (lastDefault.current !== layout.sideDefaultOpen) {
      lastDefault.current = layout.sideDefaultOpen;
      if (sidePref !== null) handlers.onSidebarPref(null);
    }
  }, [layout.sideDefaultOpen, sidePref, handlers]);

  const artifacts = conversation.artifacts;
  const frameClass = [
    "ax-frame",
    layout.stacked ? "is-stacked" : "",
    layout.sideOpen ? "" : "is-side-collapsed",
    artifactsOpen ? "" : "is-art-collapsed",
    layout.artOverlay ? "is-art-overlay" : "",
  ].join(" ");

  return (
    <section ref={rootRef} className="ax-root" aria-label="Assistant" data-session={session}>
      <div className={frameClass}>
        <HistorySidebar
          sidebar={sidebar}
          handlers={handlers}
          collapsed={!layout.sideOpen}
          onToggle={() => handlers.onSidebarPref(layout.sideOpen ? "closed" : "open")}
        />
        <main className="ax-glass ax-main" aria-label="Conversation">
          <ChatHeader
            title={conversation.title}
            projectName={conversation.projectName}
            demoLabel={demoLabel}
            onRevealProject={handlers.onRevealProject}
            sidebarOpen={layout.sideOpen}
            onToggleSidebar={() => handlers.onSidebarPref(layout.sideOpen ? "closed" : "open")}
          />
          <MessageList
            session={session}
            conversation={conversation}
            suggestions={session === "new" ? composer.suggestions : []}
            handlers={handlers}
          />
          {conversation.pendingInterrupt && handlers.onResumeInterrupt ? (
            <InterruptCard
              interrupt={conversation.pendingInterrupt}
              onDecide={handlers.onResumeInterrupt}
              busy={Boolean(composer.streaming)}
            />
          ) : null}
          <Composer session={session} composer={composer} handlers={handlers} />
        </main>
        {artifactsOpen ? (
          <ArtifactPanel
            artifacts={artifacts}
            selectedId={selectedArtifactId}
            view={artifactView}
            copied={artifactCopied}
            linkCopied={artifactLinkCopied}
            projectSpace={projectSpace}
            handlers={handlers}
          />
        ) : (
          <ArtifactRail artifacts={artifacts} projectSpace={projectSpace} handlers={handlers} />
        )}
      </div>
    </section>
  );
}
