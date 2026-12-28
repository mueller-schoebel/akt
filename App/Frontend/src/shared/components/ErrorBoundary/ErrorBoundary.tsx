/**
 * ErrorBoundary Component
 * Catches uncaught render errors and shows a translated fallback UI instead of a blank page
 */

import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { Button, Result } from 'antd'
import { ReloadOutlined } from '@ant-design/icons'
import i18n from '@shared/i18n/i18n'

/**
 * Props for the ErrorBoundary component.
 */
export interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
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
    this.state = { hasError: false }
  }

  /**
   * Derives the next state from a thrown error, flagging that the fallback UI should render.
   * @returns The next component state.
   */
  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true }
  }

  /**
   * Logs the caught render error for diagnostics.
   * @param error - The error thrown by a descendant component.
   * @param errorInfo - React-provided info about which component threw.
   */
  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught render error:', error, errorInfo)
  }

  /**
   * Renders the translated fallback UI when an error was caught, otherwise the children.
   * @returns The fallback UI or the wrapped children.
   */
  render() {
    if (this.state.hasError) {
      return (
        <Result
          status="error"
          title={i18n.t('error_boundary.title')}
          subTitle={i18n.t('error_boundary.description')}
          extra={
            <Button
              type="primary"
              icon={<ReloadOutlined />}
              onClick={() => window.location.reload()}
            >
              {i18n.t('error_boundary.reload')}
            </Button>
          }
        />
      )
    }

    return this.props.children
  }
}
