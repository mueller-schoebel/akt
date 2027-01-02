/**
 * ErrorBoundary Component
 * Catches uncaught render errors and shows a translated fallback UI instead of a blank page
 */

import { Component } from 'react'
import type { ComponentType, ErrorInfo, ReactNode } from 'react'
import { Button } from 'antd'
import { ReloadOutlined } from '@ant-design/icons'
import i18n from '@shared/i18n/i18n'
import type { ErrorResultProps } from './components/ErrorResult'

/**
 * Props for the ErrorBoundary component.
 */
export interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  /** The fallback page, once loaded. */
  Result: ComponentType<ErrorResultProps> | null
  /** The fallback page could not be loaded, e.g. after a new deployment or offline. */
  resultUnavailable: boolean
}

/**
 * ErrorBoundary - Catches uncaught render errors in its subtree and renders a translated
 * fallback UI instead of leaving the user with a blank page.
 *
 * Must be a class component: React only supports error boundaries via
 * `getDerivedStateFromError`/`componentDidCatch`, there is no hook equivalent.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  /**
   * Creates the ErrorBoundary with no error caught yet.
   * @param props - Component props.
   */
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { hasError: false, Result: null, resultUnavailable: false }
  }

  /**
   * Derives the next state from a thrown error, flagging that the fallback UI should render.
   * @returns The next component state.
   */
  static getDerivedStateFromError(): Partial<ErrorBoundaryState> {
    return { hasError: true }
  }

  /**
   * Logs the caught render error for diagnostics.
   * @param error - The error thrown by a descendant component.
   * @param errorInfo - React-provided info about which component threw.
   */
  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught render error:', error, errorInfo)
    // Ant Design's Result brings its illustrations, which the login page does not need (#64).
    import('./components/ErrorResult').then(
      (module) => this.setState({ Result: module.ErrorResult }),
      () => this.setState({ resultUnavailable: true })
    )
  }

  /**
   * Renders the translated fallback UI when an error was caught, otherwise the children.
   * @returns The fallback UI or the wrapped children.
   */
  render() {
    const { hasError, Result, resultUnavailable } = this.state
    if (hasError) {
      const title = i18n.t('error_boundary.title')
      const description = i18n.t('error_boundary.description')
      const reload = (
        <Button type="primary" icon={<ReloadOutlined />} onClick={() => window.location.reload()}>
          {i18n.t('error_boundary.reload')}
        </Button>
      )
      if (Result) return <Result title={title} subTitle={description} extra={reload} />
      if (!resultUnavailable) return null
      return (
        <div role="alert">
          <h1>{title}</h1>
          <p>{description}</p>
          {reload}
        </div>
      )
    }

    return this.props.children
  }
}
