/**
 * Elevation Token Definitions — "Papier & Türchen".
 *
 * The app has exactly one depth metaphor, and it is physical: a surface is
 * either **raised** paper (a closed door, a ticket, the today hero) or
 * **recessed** into the sheet (an opened door, an input field). Nothing is
 * "floating".
 *
 * The offsets are hard and ink-coloured rather than soft and blue. A soft
 * blue drop shadow (`0 4px 16px rgba(30, 60, 114, 0.08)`, which is what
 * this app used everywhere before) reads as dashboard chrome; a hard offset
 * reads as print.
 */

/** Depth and paper-edge tokens shared across every screen. */
export interface ElevationTokens {
  raised: string
  raisedStrong: string
  recessed: string
  overlay: string
  foldEdge: string
  foldEdgeOnPrimary: string
}

export const elevation: ElevationTokens = {
  /** Closed door, ticket, app surfaces sitting on top of the sheet. */
  raised: '1px 2px 0 rgba(14, 31, 31, 0.07)',
  /** Today's door and the hero — the only things that really lift off. */
  raisedStrong: '2px 4px 0 rgba(12, 48, 42, 0.24)',
  /** Opened door and input fields — pressed into the sheet. */
  recessed: 'inset 2px 3px 6px rgba(14, 31, 31, 0.14)',
  /** Modal dialog above the dimmed backdrop. */
  overlay: '0 12px 32px rgba(12, 48, 42, 0.30)',
  /** The fold/crease down a door's hinge edge, on paper surfaces. */
  foldEdge: 'linear-gradient(to right, rgba(14, 31, 31, 0.11), rgba(14, 31, 31, 0))',
  /** The same crease on a fir-filled surface, where ink-on-ink won't read. */
  foldEdgeOnPrimary: 'linear-gradient(to right, rgba(0, 0, 0, 0.18), rgba(0, 0, 0, 0))',
}
