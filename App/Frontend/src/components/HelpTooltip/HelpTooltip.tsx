/**
 * HelpTooltip Component
 * Single entry point for contextual help: hover/focus tooltip on pointer devices, tap popover
 * on touch devices. See Docs/guides/frontend/components/help-tooltips.md for when to use it.
 */

import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useState,
  type FocusEvent,
  type ReactElement,
} from 'react'
import { Popover, Tooltip } from 'antd'
import type { TooltipPlacement } from 'antd/es/tooltip'
import { InfoCircleOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useCoarsePointer } from '@shared/hooks/useCoarsePointer'
import * as styles from './HelpTooltip.styles'

interface HelpTooltipBaseProps {
  /** Element to explain (typically an icon-only button). Omit to render a standalone info icon. */
  children?: ReactElement
  /** Tooltip placement; defaults to `top`. */
  placement?: TooltipPlacement
}

/**
 * Props for HelpTooltip: exactly one of `helpKey` (static help text, checked by the key lint)
 * or `text` (already-translated, dynamic text such as an existing aria-label).
 */
export type HelpTooltipProps = HelpTooltipBaseProps &
  (
    | { /** i18n key following `help.<screen>.<element>`. */ helpKey: string; text?: never }
    | { /** Pre-translated help text. */ text: string; helpKey?: never }
  )

/**
 * Closes the help overlay on Escape while it is open (WCAG 1.4.13 "dismissible").
 * @param open - Whether the overlay is currently open.
 * @param close - Callback closing the overlay.
 */
function useEscapeToClose(open: boolean, close: () => void) {
  useEffect(() => {
    if (!open) return undefined
    /**
     * Closes on Escape.
     * @param event - Keyboard event.
     */
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, close])
}

/**
 * Explains an element or form field with a tooltip (pointer) or tap popover (touch).
 *
 * Wrapping a child: pointer devices get a hover+focus tooltip; touch devices keep the child's own
 * tap behaviour (a tap must run the action, not open help) and rely on its `aria-label`.
 * Without a child: renders an info icon button whose tooltip/popover carries the text.
 * @example
 * <HelpTooltip helpKey="help.entityList.edit">
 *   <Button type="text" icon={<EditOutlined />} />
 * </HelpTooltip>
 * @param props - Component props.
 * @param props.helpKey - i18n key `help.<screen>.<element>` (mutually exclusive with `text`).
 * @param props.text - Pre-translated help text (mutually exclusive with `helpKey`).
 * @param props.children - Element to explain; omit for a standalone info icon.
 * @param props.placement - Tooltip placement, default `top`.
 * @returns The help-enabled element.
 */
export function HelpTooltip({ helpKey, text, children, placement = 'top' }: HelpTooltipProps) {
  const { t } = useTranslation('shared')
  const coarse = useCoarsePointer()
  const descriptionId = useId()
  const [open, setOpen] = useState(false)
  const [keyboardFocus, setKeyboardFocus] = useState(false)
  const helpText = helpKey === undefined ? text : t(helpKey)
  useEscapeToClose(open, () => setOpen(false))

  if (children !== undefined && isValidElement<{ 'aria-label'?: string }>(children)) {
    const labelled =
      children.props['aria-label'] === undefined
        ? cloneElement(children, { 'aria-label': helpText })
        : children
    if (coarse) return labelled
    return (
      <Tooltip
        title={helpText}
        placement={placement}
        trigger={['hover', 'focus']}
        open={open}
        onOpenChange={setOpen}
      >
        {labelled}
      </Tooltip>
    )
  }

  /**
   * Shows the focus ring only for keyboard focus (:focus-visible).
   * @param event - Focus event.
   * @returns Nothing.
   */
  const handleFocus = (event: FocusEvent<HTMLElement>) =>
    setKeyboardFocus(event.currentTarget.matches(':focus-visible'))

  const trigger = (
    <button
      type="button"
      style={{ ...styles.trigger, ...(keyboardFocus ? styles.focusRing : {}) }}
      aria-label={t('help.common.info_label')}
      aria-describedby={descriptionId}
      onFocus={handleFocus}
      onBlur={() => setKeyboardFocus(false)}
    >
      <InfoCircleOutlined aria-hidden />
      <span id={descriptionId} style={styles.visuallyHidden}>
        {helpText}
      </span>
    </button>
  )

  return coarse ? (
    <Popover
      content={helpText}
      placement={placement}
      trigger="click"
      open={open}
      onOpenChange={setOpen}
    >
      {trigger}
    </Popover>
  ) : (
    <Tooltip
      title={helpText}
      placement={placement}
      trigger={['hover', 'focus']}
      open={open}
      onOpenChange={setOpen}
    >
      {trigger}
    </Tooltip>
  )
}
