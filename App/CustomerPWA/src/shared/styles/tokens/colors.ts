/**
 * Color Token Definitions — "Papier & Türchen".
 *
 * These values deliberately do NOT mirror `App/Frontend`'s tokens (they
 * did until this redesign). The mainline app is administrative software
 * where a neutral navy-on-blue-grey palette is appropriate; this is a
 * consumer-facing Advent calendar, and inheriting that palette is what
 * made the PWA read as a government appointment portal.
 *
 * The palette is a printed-paper metaphor, and it is built on two kinds of
 * deliberate imbalance — a fully harmonised palette looks machine-mixed:
 *
 * 1. **Warm ground, cold ink.** The paper is warm; everything printed on
 *    it is cool. That tension is what physical printing looks like, and an
 *    earlier version of this file lacked it entirely: paper, green, red,
 *    gold and even the grey were all warm, which read as a filter applied
 *    to a palette rather than a set of decisions.
 * 2. **One accent, everything else quiet.** `win` is the only chromatic
 *    accent here. Every other token is muted on purpose so that it has
 *    somewhere to stand out against.
 *
 * Two rules keep `win` meaningful:
 *
 * - **It means exactly one thing.** A win. The moment vermilion becomes
 *   decorative, winning stops reading as special.
 * - **It is a surface colour, not a body-text colour.** `win` clears 3:1
 *   on every cream surface (3.6:1 on `background`, 3.1:1 on
 *   `surfaceVariant`, 3.7:1 on `surface`) — enough for the win dot,
 *   borders and fills, not for copy. It is deliberately a deeper brass
 *   than the obvious `#C08A2E`, which reaches only 2.8:1 on paper and 2.4:1
 *   on `surfaceVariant` and so was never actually legible as a marker.
 *   On a `primary` fill it drops to 2.8:1, so win *text* on fir uses
 *   `winOnPrimary` (5.9:1) instead. The one place `win` sits directly on
 *   fir is the decorative ring around today's hero, which carries no
 *   information the fill and shadow don't already carry — no single mid-tone
 *   accent can clear 3:1 against both the cream surfaces and the fir one,
 *   so that ring is a deliberate exception rather than a value to keep
 *   re-tuning.
 */

/** Semantic color tokens shared across every screen. */
export interface ColorTokens {
  primary: string
  primaryLight: string
  primaryDark: string
  success: string
  successSurface: string
  warning: string
  warningSurface: string
  error: string
  errorSurface: string
  info: string
  win: string
  winOnPrimary: string
  background: string
  surface: string
  surfaceVariant: string
  textPrimary: string
  textSecondary: string
  textOnPrimary: string
  border: string
}

/**
 * Color token values.
 */
export const colors: ColorTokens = {
  /** Tanne — primary: today's door, active tab, primary buttons. */
  primary: '#14453C',
  /** Tanne hell — hover/secondary emphasis on fir surfaces. */
  primaryLight: '#21604F',
  /** Tanne tief — pressed states, borders and shadows on fir surfaces. */
  primaryDark: '#0C302A',
  success: '#21604F',
  /** Quiet fir tint behind a "delivered" badge. */
  successSurface: '#E4EDE7',
  /** Muted ochre for "in progress" — deliberately dull, not the old brass. */
  warning: '#80612A',
  warningSurface: '#EFE7D6',
  /**
   * Backstein — errors and destructive actions. Dull, so it never competes
   * with `win` for attention.
   */
  error: '#8E3B2F',
  errorSurface: '#F0E2DE',
  info: '#14453C',
  /** Messing — wins only. */
  win: '#A87A24',
  /**
   * A lighter screen of the same ink, for win text on a `primary` fill,
   * where `win` itself only reaches 2.8:1.
   */
  winOnPrimary: '#E8B95C',
  /** Papier — the app's ground. The one warm surface. */
  background: '#FAF6EE',
  /** Raised paper: a closed door, a ticket. */
  surface: '#FFFCF4',
  /** Recessed paper: an opened door, an input field. */
  surfaceVariant: '#EFE5D4',
  /** Tinte — cold near-black, never pure black. */
  textPrimary: '#0E1F1F',
  /**
   * Neutral-cool grey for supporting copy; deliberately not tinted toward
   * the accent, which is the move that flattened the old palette.
   */
  textSecondary: '#576666',
  /** Paper-toned text for use on `primary` fills. */
  textOnPrimary: '#FAF6EE',
  /** Hairline rules and door edges. */
  border: '#D9CFBE',
}
