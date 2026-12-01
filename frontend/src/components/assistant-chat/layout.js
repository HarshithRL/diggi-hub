// Layout rules for the Assistant chat, measured from the chat root's own width (the module rail takes space,
// so viewport breakpoints would be wrong). Pure so it can be unit tested.
export const BREAKPOINTS = {
  stack: 760, // below this, the three panels stack vertically
  overlay: 1000, // below this, the artifacts panel floats over the chat
  wide: 1280, // at or above this, the history sidebar opens by default
};

/**
 * @param {number} width           Width of the chat root in px.
 * @param {"open"|"closed"|null} sidePref  The user's choice, or null to follow the breakpoints.
 * @returns {{ stacked: boolean, sideOpen: boolean, sideDefaultOpen: boolean, artOverlay: boolean }}
 */
export function computeLayout(width, sidePref) {
  const stacked = width < BREAKPOINTS.stack;
  const sideDefaultOpen = width >= BREAKPOINTS.wide;
  const sideOpen = stacked ? true : sidePref ? sidePref === "open" : sideDefaultOpen;
  const artOverlay = !stacked && (width < BREAKPOINTS.overlay || (sideOpen && width < BREAKPOINTS.wide));
  return { stacked, sideOpen, sideDefaultOpen, artOverlay };
}
