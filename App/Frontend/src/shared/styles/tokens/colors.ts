/**
 * Color Token Definitions
 *
 * Semantic color palette for AdventskalenderTombola — the Müller & Schoebel
 * Digital Partner GbR "Mint-Warm" corporate identity (AT-129), sourced from
 * the company's own CI kit (Mint-Warm/theme.css). success/warning/error/info
 * are functional status colors, deliberately left as-is rather than mapped
 * onto the brand accent — they signal outcome, not brand.
 *
 * Runtime theming (AT-292): this file is the LIGHT palette; `colors.dark.ts`
 * holds the dark one. Both are switched via CSS variables, not re-imported.
 *
 * Token groups (AT-290): brand, status, surface*, text*, border*, role*,
 * and `*OnDark` (content on the dark primary header/drawer). Every token is
 * named by purpose, never by colour value, so a
 * later palette swap (light "Mint-Warm" refresh, dark mode) only edits the
 * values in this file. This is the ONLY place hex/rgb(a) literals may live
 * (enforced by `npm run lint:colors`).
 */

/** Semantic Tag variants (AT-331); Ant Design preset/status colours map onto these. */
export type TagVariant = 'Success' | 'Gold' | 'Orange' | 'Error' | 'Info' | 'Purple' | 'Cyan'

/** Tag text/background/border per variant; text is AA (>= 4.5:1) on its background. */
export type TagColorTokens = {
  [K in `tag${TagVariant}${'Text' | 'Bg' | 'Border'}`]: string
}

/**
 * Semantic colour tokens (flat; grouped by prefix).
 */
export interface ColorTokens extends TagColorTokens {
  primary: string
  primaryLight: string
  primaryDark: string
  /** Brand accent (Mint-Warm's mint/turquoise) — decorative use only. */
  accent: string
  accentDark: string
  /**
   * Same hue as `accent` but darkened for ~5:1 contrast — the CI kit's own
   * fix for accent-on-white text/thin lines, which measured only ~1.9:1.
   * Use this, not `accent`, for anything that needs to be legible as text.
   */
  accentInk: string
  /** Brand colour for data marks (chart bars, tags) — navy in light, mint in dark. */
  chartPrimary: string
  success: string
  warning: string
  error: string
  info: string
  background: string
  surface: string
  surfaceVariant: string
  textPrimary: string
  textSecondary: string
  border: string
  /** Neutral surface for subtle fills (e.g. placeholder/dashed controls). */
  surfaceSubtle: string
  /** Neutral surface for chips and filter bars. */
  surfaceMuted: string
  /** Light informational tint (selected/highlighted option). */
  surfaceInfo: string
  /** Light hint panel (e.g. password requirement box). */
  surfaceHint: string
  /** Muted secondary text (captions, "no data" labels). */
  textMuted: string
  /** Placeholder / empty-state text. */
  textPlaceholder: string
  /** Emphasised text on hint panels (panel headings). */
  textEmphasis: string
  /** Subdued text on hint panels (unmet requirement). */
  textSubtle: string
  /** Body text in descriptive lists. */
  textBody: string
  /** Scrollbar track (AT-236) — blends into the page background. */
  scrollbarTrack: string
  /** Scrollbar thumb (AT-236) — >= 3:1 against the track so it is visible. */
  scrollbarThumb: string
  /** Scrollbar thumb hover/active state. */
  scrollbarThumbHover: string
  /** Inactive icon (e.g. unmet requirement marker). */
  iconInactive: string
  /** Hairline divider between sections of a card/modal. */
  borderSubtle: string
  /** Standard control/section border. */
  borderDefault: string
  /** Border of hint panels. */
  borderHint: string
  /** Status: informational / in progress. */
  statusInfo: string
  /** Status: done / positive. */
  statusSuccess: string
  /** Status: positive emphasis (statistics value). */
  statusSuccessStrong: string
  /** Status: failed / negative. */
  statusError: string
  /** Role badge for administrators. */
  roleAdmin: string
  /** Role badge for regular users. */
  roleUser: string
  /** Active-item indicator in the dark navigation drawer. */
  navActiveIndicator: string
  /** Text/icons on the dark primary background (header, drawer, auth branding). */
  textOnDark: string
  /** Strong text on dark background (auth branding subtitle). */
  textOnDarkStrong: string
  /** Primary text on dark background (nav items). */
  textOnDarkRegular: string
  /** Secondary text on dark background (company name, hints). */
  textOnDarkMuted: string
  /** Subtle fill on dark background (nav hover). */
  surfaceOnDarkSubtle: string
  /** Stronger fill on dark background (nav active item). */
  surfaceOnDarkActive: string
  /** Divider on dark background. */
  borderOnDark: string
}

/**
 * Light-palette colour token values (raw hex). The dark counterpart lives in
 * `colors.dark.ts`; components never import either directly — they read
 * `theme.colors.*`, which resolves to a CSS custom property (see `colorVars.ts`).
 */
export const colors: ColorTokens = {
  primary: '#223A52',
  primaryLight: '#2F4E6E',
  primaryDark: '#152A3D',
  accent: '#5FD8CC',
  accentDark: '#34AFA2',
  accentInk: '#347770',
  chartPrimary: '#223A52',
  success: '#10b981',
  warning: '#f59e0b',
  error: '#cf1322', // error texts and danger buttons need >= 4.5:1
  info: '#3b82f6',
  background: '#FBFAF7',
  surface: '#FFFFFF',
  surfaceVariant: '#F3F1EC',
  textPrimary: '#2D2D2D',
  textSecondary: '#55554F',
  border: '#EAE7DF',
  surfaceSubtle: '#fafafa',
  surfaceMuted: '#f0f0f0',
  surfaceInfo: '#f0f5ff',
  surfaceHint: '#f9fafb',
  textMuted: '#6b6b64',
  textPlaceholder: '#707069',
  textEmphasis: '#374151',
  textSubtle: '#6b7280',
  textBody: '#4b5563',
  scrollbarTrack: '#FBFAF7',
  scrollbarThumb: '#8F8D84',
  scrollbarThumbHover: '#55554F',
  iconInactive: '#d1d5db',
  borderSubtle: '#f0f0f0',
  borderDefault: '#d9d9d9',
  borderHint: '#e5e7eb',
  statusInfo: '#0958d9',
  statusSuccess: '#52c41a',
  statusSuccessStrong: '#2f6f00',
  statusError: '#cf1322',
  roleAdmin: '#fbbf24',
  roleUser: '#34d399',
  navActiveIndicator: '#ffd54f',
  textOnDark: '#ffffff',
  textOnDarkStrong: 'rgba(255,255,255,0.9)',
  textOnDarkRegular: 'rgba(255, 255, 255, 0.85)',
  textOnDarkMuted: 'rgba(255, 255, 255, 0.65)',
  surfaceOnDarkSubtle: 'rgba(255, 255, 255, 0.08)',
  surfaceOnDarkActive: 'rgba(255, 255, 255, 0.12)',
  borderOnDark: 'rgba(255, 255, 255, 0.15)',
  tagSuccessText: '#237804',
  tagSuccessBg: '#f6ffed',
  tagSuccessBorder: '#b7eb8f',
  tagGoldText: '#874d00',
  tagGoldBg: '#fffbe6',
  tagGoldBorder: '#ffe58f',
  tagOrangeText: '#ad4e00',
  tagOrangeBg: '#fff7e6',
  tagOrangeBorder: '#ffd591',
  tagErrorText: '#a8071a',
  tagErrorBg: '#fff1f0',
  tagErrorBorder: '#ffa39e',
  tagInfoText: '#003eb3',
  tagInfoBg: '#e6f4ff',
  tagInfoBorder: '#91caff',
  tagPurpleText: '#391085',
  tagPurpleBg: '#f9f0ff',
  tagPurpleBorder: '#d3adf7',
  tagCyanText: '#006d75',
  tagCyanBg: '#e6fffb',
  tagCyanBorder: '#87e8de',
}
