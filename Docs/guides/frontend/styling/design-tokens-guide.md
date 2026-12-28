# Using Design Tokens

**Quick Reference:** Use type-safe token accessors instead of hardcoding values. This ensures consistency, enables future theming, and prevents design drift.

## Token Categories

### Colors

Use `getColor()` for semantic colors. Prevents hardcoded hex values.

```typescript
import { getColor } from '@/shared/styles'

const cardColor = getColor('surface')
const borderColor = getColor('border')
const errorColor = getColor('error')
```

**Available colors:**

- Brand: `primary`, `primaryLight`, `primaryDark`, `accent`, `accentDark`, `accentInk`
- Status: `success`, `warning`, `error`, `info`, plus `statusInfo`, `statusSuccess`, `statusSuccessStrong`, `statusError`
- Surface: `background`, `surface`, `surfaceVariant`, `surfaceSubtle`, `surfaceMuted`, `surfaceInfo`, `surfaceHint`
- Text: `textPrimary`, `textSecondary`, `textMuted`, `textPlaceholder`, `textEmphasis`, `textSubtle`, `textBody`
- Border: `border`, `borderSubtle`, `borderDefault`, `borderHint`
- Roles/nav: `roleAdmin`, `roleUser`, `navActiveIndicator`, `iconInactive`
- On dark (header, drawer, auth branding): `textOnDark`, `textOnDarkStrong`, `textOnDarkRegular`, `textOnDarkMuted`, `surfaceOnDarkSubtle`, `surfaceOnDarkActive`, `borderOnDark`

Tokens are named by purpose, never by colour value. A palette change only edits
`tokens/colors.ts` (light) and `tokens/colors.dark.ts` (dark).

#### Light / dark theming (AT-292)

`theme.colors.*` (and `getColor()`) return `var(--color-*)` references, not hex.
`buildColorVarsCss()` (injected by `injectGlobalStyles`) defines the variables for
light on `:root` and for dark on `:root[data-theme='dark']`, so every inline
style, style object and SVG fill switches with **no hook and no re-render**.
Do not read the raw `colors` object in components (it is static light hex).

- **Raw values** (Ant Design seed tokens, contrast maths, canvas): use
  `palettes[resolved]` from `tokens`, with `resolved` from `useThemeMode()`.
- **Ant Design**: `ThemeProvider` (`shared/context/ThemeContext`) passes
  `createAntDesignTheme(resolved)` — `darkAlgorithm` plus the dark palette; in dark
  the mint `accent` is the interactive colour (`colorPrimary`).
- **Choice** (Hell / Dunkel / System) lives in `localStorage['theme-mode']`
  (try/catch), falls back to `prefers-color-scheme` and follows OS changes on
  `System`. `ThemeToggle` sits in `AppHeader` (desktop and mobile).
- **No flash**: `public/theme-init.js` is a render-blocking *external* script
  (CSP is `script-src 'self'`, no inline) that sets `data-theme` before first paint;
  `themeInit.test.ts` pins parity with `resolveMode`. `ThemeProvider` keeps the
  `theme-color` meta (header colour) in sync.
- **Adding a token**: add it to `ColorTokens`, both palettes, and — if it is
  text — a pair in `colors.contrast.test.ts` / `colors.dark.contrast.test.ts`.
- Exports/PDF/print stay light (audited in AT-293).

#### No colour literals outside the token files (AT-290)

`npm run lint:colors` (part of `npm run lint`) fails on hex, `rgb[a]()`, `hsl[a]()`
and named colours (`'white'`, ...) in style properties anywhere in `src/` except
`src/shared/styles/tokens/`. Documented exceptions:

- Ant Design preset names in JSX props (`<Tag color="green">`) are palette keys, not values.
- Test files and comments are not scanned.
- A single line may end in `// color-literal-ok: <reason>` (e.g. a chart or
  export library that demands a literal). The reason is mandatory. None exist today.

Parity with the former literals is pinned by `tokens/colors.test.ts`; update it
together with the palette when a colour change is intended.

### Spacing

Use `getSpacing()` instead of hardcoding pixels. Base unit = 4px.

```typescript
import { getSpacing } from '@/shared/styles'

const padding = getSpacing('md') // 16
const margin = getSpacing('lg') // 24
const gutter = getSpacing('xs') // 4
```

**Available spacing:**

- `xs` (4px) - tight gaps
- `sm` (8px) - small padding
- `md` (16px) - default padding
- `lg` (24px) - section spacing
- `xl` (32px) - large gaps
- `xxl` (48px) - max spacing

### Typography

Use `getTypography()` for font properties.

```typescript
import { getTypography } from '@/shared/styles'

const headingSize = getTypography('fontSizeHeading2') // 24
const boldWeight = getTypography('fontWeightStrong') // 700
```

**Available tokens:**

- `fontSize`, `fontSizeHeading1`, `fontSizeHeading2`, `fontSizeHeading3`, `fontSizeSmall`
- `fontWeight`, `fontWeightMedium`, `fontWeightStrong`
- `fontFamily`

### Other Tokens

- **Borders:** `getBorderRadius()`
- **Sizes:** `getComponentSize()` (button heights, icon sizes)
- **Shadows:** `getShadow()` (elevation shadows)
- **Z-Index:** Access via `theme.zIndex` (layering)

## Component Styles Pattern

Always extract inline styles to colocated `.styles.ts` files using token accessors.

**Before (❌ inline styles):**

```typescript
export function Card() {
  return (
    <div style={{ padding: 16, backgroundColor: '#ffffff', borderRadius: 8 }}>
      Content
    </div>
  )
}
```

**After (✅ tokens + colocated styles):**

```typescript
// Card.styles.ts
import { createComponentStyles, getSpacing, getColor, getBorderRadius } from '@/shared/styles'

export const styles = createComponentStyles({
  card: {
    padding: getSpacing('md'),
    backgroundColor: getColor('surface'),
    borderRadius: getBorderRadius('md'),
  }
})

// Card.tsx
import { styles } from './Card.styles'

export function Card() {
  return <div style={styles.card}>Content</div>
}
```

## Why Use Tokens?

1. **Consistency** - Single source of truth prevents design drift
2. **Maintainability** - Change token value → updates everywhere
3. **Theming** - Prepare for light/dark mode without code changes
4. **Type Safety** - Catch invalid token names at compile time
5. **Documentation** - Self-documenting intent (semantic names)

## Common Mistakes

❌ **Hardcoding values:**

```typescript
// DON'T - breaks design consistency
style={{ padding: 16, color: '#1e3c72' }}
```

✅ **Use token accessors:**

```typescript
// DO - maintains design system
style={{ padding: getSpacing('md'), color: getColor('primary') }}
```

## Dark mode checks (AT-293)

When adding UI, check it in dark mode (header toggle, also on the login screen):

- **Third-party colours are not themed.** recharts hard-codes light greys for ticks, grid and tooltip; use the shared props in `DashboardScreen/chartStyles.ts` for any new chart. Ant Design `<Tag color>` accepts presets (`success`, `cyan`, ...) but not `var(--color-*)` (it falls back to a light grey).
- **Ant Design's derived greys can fail AA.** Secondary/description text, placeholders and table empty text are pinned to palette tokens in `createAntDesignTheme`; verify new pairs in `colors.dark.contrast.test.ts`.
- **Print stays light.** `ThemeProvider` switches to the light theme on `beforeprint` and restores it on `afterprint`. Exports (PDF, Excel, CSV, QR PNG/SVG) are generated server-side and never themed; QR codes stay black on white.
- **Quick contrast scan:** in dark mode, compute `color` against the effective background of every text node and flag ratios below 4.5:1 (3:1 for large text); disabled controls are exempt.

## Next Steps

- See [Component Styles Guide](./component-styles-guide.md) for `.styles.ts` pattern
- See [Import Patterns](../architecture/import-patterns.md) for full import reference
- See implementation in `src/shared/styles/tokens/` directory for all token definitions
