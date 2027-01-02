import {
  Children,
  Fragment,
  cloneElement,
  isValidElement,
  type ReactElement,
  type ReactNode,
} from 'react'
import { Button, Popconfirm, Space } from 'antd'
import { HelpTooltip } from '@components/HelpTooltip'
import { DeleteConfirm } from '@components/DeleteConfirm'

type ChildrenProps = { children?: ReactNode }
type ButtonProps = { 'aria-label'?: string; title?: string; icon?: ReactNode; children?: ReactNode }

/**
 * Accessible name of an icon-only antd Button (`aria-label`, else `title`).
 * @param node - Candidate element.
 * @returns The label, or undefined when the node is not a labelled icon-only Button.
 */
function iconButtonLabel(node: ReactNode): string | undefined {
  if (!isValidElement<ButtonProps>(node) || node.type !== Button) return undefined
  const { icon, children } = node.props
  if (!icon || (children !== undefined && children !== null && children !== false)) return undefined
  return node.props['aria-label'] ?? node.props.title
}

/**
 * Gives every labelled icon-only action in a node tree a help tooltip (AT-296), so custom
 * `additionalActions` inherit it centrally. Descends into fragments, `Space`, `Popconfirm` and `DeleteConfirm`;
 * everything else (text buttons, unlabelled buttons, existing Tooltips, custom components
 * such as PersonExportAction) is returned untouched.
 * @param node - Actions as returned by an `additionalActions` callback.
 * @returns The same tree with labelled icon-only buttons wrapped in `HelpTooltip`.
 */
export function withActionTooltips(node: ReactNode): ReactNode {
  if (Array.isArray(node)) return node.map((child) => withActionTooltips(child))
  if (!isValidElement(node)) return node

  const label = iconButtonLabel(node)
  if (label !== undefined) return <HelpTooltip text={label}>{node as ReactElement}</HelpTooltip>

  if (node.type === Popconfirm || node.type === DeleteConfirm) {
    const inner = (node.props as ChildrenProps).children
    const innerLabel = iconButtonLabel(inner)
    return innerLabel === undefined ? node : <HelpTooltip text={innerLabel}>{node}</HelpTooltip>
  }

  if (node.type === Fragment || node.type === Space) {
    const { children } = node.props as ChildrenProps
    return cloneElement(
      node as ReactElement<ChildrenProps>,
      undefined,
      ...Children.toArray(children).map(withActionTooltips)
    )
  }
  return node
}
