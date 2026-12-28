/**
 * LoadingAnimation Component
 *
 * Renders a festive Christmas tree pictogram that builds up layer-by-layer
 * in an infinite loop, providing a delightful loading experience across
 * the customer portal.
 */

import type { CSSProperties } from 'react'
import { useTranslation } from 'react-i18next'
import * as styles from './LoadingAnimation.styles'

/** Props for {@link LoadingAnimation}. */
export interface LoadingAnimationProps {
  /**
   * Accessible text label describing what is currently loading.
   * If omitted, defaults to the translated "Wird geladen …" string.
   */
  label?: string
  /**
   * Visual size:
   * - `'small'`: compact (32x40) for buttons or dense lists.
   * - `'medium'`: standard (56x70) for section cards and lists.
   * - `'large'`: prominent (80x100) for hero screens.
   * @default 'medium'
   */
  size?: styles.LoadingSize
  /**
   * Visual color variant:
   * - `'default'`: fir green on paper ground.
   * - `'onPrimary'`: brass and warm paper on dark fir ground (e.g. today's hero door).
   * @default 'default'
   */
  variant?: styles.LoadingVariant
  /** Optional container style overrides. */
  style?: CSSProperties
  /** Optional className for the root element. */
  className?: string
}

/**
 * Renders an animated Christmas tree loading indicator with an accessible label.
 * @param props - Component props.
 * @param props.label - Accessible label describing what is loading.
 * @param props.size - Visual dimension preset ('small' | 'medium' | 'large').
 * @param props.variant - Visual color variant ('default' | 'onPrimary').
 * @param props.style - Optional style overrides for the container.
 * @param props.className - Optional className for the root element.
 * @returns The loading animation markup.
 */
export function LoadingAnimation({
  label,
  size = 'medium',
  variant = 'default',
  style,
  className,
}: LoadingAnimationProps) {
  const { t } = useTranslation()
  const displayLabel = label ?? t('common.loading')
  const palette = styles.PALETTES[variant]
  const svgBox = styles.getSvgBox(size)
  const labelStyle = styles.getLabelStyle(variant)

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={displayLabel}
      className={className}
      data-testid="loading-animation"
      style={{ ...styles.container, ...style }}
    >
      <svg
        viewBox="0 0 64 80"
        style={svgBox}
        aria-hidden="true"
        data-testid="loading-tree-svg"
      >
        {/* 1. Trunk */}
        <rect
          x="28"
          y="71"
          width="8"
          height="8"
          rx="1.5"
          className="pwa-tree-trunk"
          fill={palette.trunk}
        />

        {/* 2. Lower tier (Tier 1) */}
        <path
          d="M 32 46 L 52 70 Q 52 72 49 72 L 15 72 Q 12 72 12 70 Z"
          className="pwa-tree-tier-1"
          fill={palette.foliage}
        />

        {/* 3. Middle tier (Tier 2) */}
        <path
          d="M 32 28 L 47 50 Q 47 52 44 52 L 20 52 Q 17 52 17 50 Z"
          className="pwa-tree-tier-2"
          fill={palette.foliageTier2}
        />

        {/* 4. Upper tier / Crown (Tier 3) */}
        <path
          d="M 32 14 L 42 34 Q 42 36 39 36 L 25 36 Q 22 36 22 34 Z"
          className="pwa-tree-tier-3"
          fill={palette.foliageTier3}
        />

        {/* 5. Baubles / Festive ornaments */}
        <g className="pwa-tree-baubles" fill={palette.bauble}>
          <circle cx="20" cy="66" r="2.2" />
          <circle cx="44" cy="66" r="2.2" />
          <circle cx="25" cy="46" r="1.8" />
          <circle cx="39" cy="46" r="1.8" />
          <circle cx="32" cy="27" r="1.6" />
        </g>

        {/* 6. Glowing Star at apex */}
        <path
          d="M 32 4 L 34 10 L 40 12 L 34 14 L 32 20 L 30 14 L 24 12 L 30 10 Z"
          className="pwa-tree-star"
          fill={palette.star}
        />
      </svg>

      {displayLabel && <span style={labelStyle}>{displayLabel}</span>}
    </div>
  )
}

export default LoadingAnimation
