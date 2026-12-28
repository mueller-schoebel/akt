# Design Tokens

Light theme "Mint-Warm" (Müller & Schoebel Digital Partner CI, Beschluss-015, AT-291).
Values live **only** in `App/Frontend/src/shared/styles/tokens/`; components use semantic
names (never hex literals - `npm run lint:colors`). `createAntDesignTheme()` in
`shared/styles/theme.ts` maps them onto Ant Design tokens.

## Colors

| Token | Value | Use |
| --- | --- | --- |
| `primary` / `primaryLight` | #223A52 / #2F4E6E | Main actions, header |
| `accent` | #5FD8CC | Large decorative areas only (header line); ~1.9:1 on white, never text |
| `accentDark` | #34AFA2 | Decorative/fills; ~2.7:1 on white, not for text |
| `accentInk` | #347770 | Text and links on light grounds (~5.2:1); AntD `colorLink` |
| `background` / `surface` / `surfaceVariant` | #FBFAF7 / #FFFFFF / #F3F1EC | Page, cards, subtle panels |
| `textPrimary` / `textSecondary` / `textMuted` | #2D2D2D / #55554F / #6B6B64 | Body, secondary, captions |
| `border` | #EAE7DF | Hairlines (AntD `colorBorderSecondary`) |
| `scrollbarTrack` / `scrollbarThumb` / `scrollbarThumbHover` | #FBFAF7 / #8F8D84 / #55554F | Themed scrollbar (AT-236) |
| `success` / `warning` / `error` / `info` | - | Functional status colors, not brand |

Text/background pairs are enforced to WCAG AA (4.5:1, UI 3:1) by
`tokens/colors.contrast.test.ts` using `functions/contrast.ts`. Adding a text token means
adding its pair there.

## Typography

Self-hosted via `@fontsource` (`src/fonts.css`, AT-228) - no Google Fonts CDN (GDPR).

```tsx
fontFamily:        Inter          // body
fontFamilyHeading: Space Grotesk  // h1-h6, .ant-typography-title
fontSize: 16px; fontSizeHeading1: 32px; fontSizeHeading2: 24px; fontSizeHeading3: 20px
fontWeight: 400; fontWeightStrong: 600
```

## Shape and sizing

```tsx
borderRadius.md: 8px     // controls (AntD borderRadius)
borderRadius.ui: 18px    // CI container radius (AntD borderRadiusLG, Card)
controlHeight: 44px; controlHeightLG: 48px
```

## Header

`App/AppHeader` is the single header for the organisation and the SuperAdmin shell
(AT-238); only its children (year selector, menus) differ. Logo and title sit inline
(AT-237); a 3px `accent` line closes the bar.

## Dark mode

Not part of this theme (AT-292). Tokens are semantic so dark values can be swapped in the
token files without touching components.
