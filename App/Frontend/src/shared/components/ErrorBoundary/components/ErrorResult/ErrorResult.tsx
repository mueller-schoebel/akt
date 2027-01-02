import type { ReactNode } from 'react'
import { Result } from 'antd'

/** Props of {@link ErrorResult}. */
export interface ErrorResultProps {
  title: ReactNode
  subTitle: ReactNode
  extra: ReactNode
}

/**
 * The page the error boundary shows, loaded only after an error (#64).
 * @param props - Component props.
 * @param props.title - Headline.
 * @param props.subTitle - Explanation.
 * @param props.extra - Action below the text.
 * @returns Ant Design's error result.
 */
export function ErrorResult({ title, subTitle, extra }: ErrorResultProps) {
  return <Result status="error" title={title} subTitle={subTitle} extra={extra} />
}
