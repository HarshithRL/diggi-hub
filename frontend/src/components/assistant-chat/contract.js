/**
 * Props contract for <AssistantChat>. This is the only interface between the chat
 * design (this folder) and whatever supplies data (a module page). Nothing here
 * imports a router, an API client or a module. Change the design freely inside
 * this folder; change this file only when the data shape itself changes.
 *
 * @typedef {"project" | "standalone" | "new"} SessionKind
 *
 * @typedef {Object} ChatListItem
 * @property {string} id
 * @property {string} title
 * @property {boolean} current
 * @property {string} [projectName]   Shown under the title in Recents.
 *
 * @typedef {Object} ProjectItem
 * @property {string} id
 * @property {string} name
 * @property {boolean} open           Expanded in the sidebar.
 * @property {ChatListItem[]} chats
 *
 * @typedef {Object} RecentGroup
 * @property {string} when            "Today", "Yesterday", ...
 * @property {ChatListItem[]} chats
 *
 * @typedef {Object} Step
 * @property {string} title
 * @property {string} detail
 * @property {boolean} [live]         The step in progress (pulsing dot).
 *
 * @typedef {Object} Turn
 * @property {string} id
 * @property {string} ask
 * @property {boolean} running        True while the thought process is playing.
 * @property {boolean} thoughtOpen
 * @property {string} thoughtTitle    "Thinking…" or "Thought process".
 * @property {string} thoughtMeta     "step 2 of 5" or "5 steps · 6 s".
 * @property {Step[]} steps
 * @property {string[]} paragraphs
 * @property {string[]} artifactIds   Chips shown under the reply.
 * @property {"up" | "down" | null} feedback
 * @property {string | null} reason   Chosen dislike reason.
 * @property {boolean} copied
 * @property {{current: number, total: number}} version
 *
 * @typedef {"chart" | "table" | "query" | "doc" | "dashboard" | "slides" | "worksheet"} ArtifactKind
 *
 * @typedef {Object} Artifact
 * @property {string} id
 * @property {ArtifactKind} kind      Picks the renderer (see artifactRenderers.jsx).
 * @property {string} kindLabel       "Chart", "Table", "SQL", "Document".
 * @property {string} title
 * @property {Object} data            Shape depends on kind, see artifactRenderers.jsx.
 *
 * @typedef {Object} Conversation
 * @property {string} id
 * @property {string} title
 * @property {string} [projectName]
 * @property {string} [subtitle]      Empty-state line, e.g. "Product line A · Plant A · Week 47".
 * @property {Turn[]} turns
 * @property {Artifact[]} artifacts
 *
 * @typedef {Object} ModelChoice
 * @property {string} id
 * @property {string} label
 * @property {"model" | "alias"} [kind]
 * @property {string} [family]
 * @property {string} [description]
 * @property {string} [target]
 * @property {string[]} [aliases]
 * @property {boolean} [isDefault]
 *
 * @typedef {Object} AssistantChatProps
 * @property {SessionKind} session
 * @property {Conversation} conversation
 * @property {{projects: ProjectItem[], recents: RecentGroup[], query: string, noMatch: boolean}} sidebar
 * @property {{suggestions: string[], projectChoices: {id: string|null, label: string, on: boolean}[],
 *   projectLabel: string, menuOpen: boolean, models?: ModelChoice[], selectedModelId?: string,
 *   selectedModelLabel?: string, modelMenuOpen?: boolean, streaming?: boolean,
 *   scope: string, placeholder: string, disclaimer: string}} composer
 * @property {string | null} selectedArtifactId
 * @property {boolean} artifactsOpen
 * @property {boolean} artifactCopied
 * @property {string} [demoLabel]
 * @property {Object} handlers        See AssistantChat.jsx for the full list of on* callbacks.
 */
export const ARTIFACT_KINDS = ["chart", "table", "query", "doc", "dashboard", "slides", "worksheet"];
