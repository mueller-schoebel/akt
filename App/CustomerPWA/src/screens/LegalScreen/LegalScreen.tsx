/** Renders /impressum or /datenschutz (DSGVO-13-01). */

import { useTranslation } from 'react-i18next'
import { PageContainer, ScreenTitle, Section } from '../../components'
import * as styles from './LegalScreen.styles'

/** Which legal document to render. */
export type LegalDocument = 'impressum' | 'datenschutz'

/** Props for {@link LegalScreen}. */
export interface LegalScreenProps {
  document: LegalDocument
}

/** One heading + body section of a legal document. */
interface LegalSection {
  heading: string
  body: string
}

/**
 * Renders a legal document page for the given document.
 * @param props - Component props.
 * @param props.document - Which document to render.
 * @returns The legal page markup.
 */
export function LegalScreen({ document }: LegalScreenProps) {
  const { t } = useTranslation()
  const sections = t(`legal.${document}Sections`, { returnObjects: true }) as LegalSection[]

  return (
    <PageContainer>
      <ScreenTitle title={t(`legal.${document}Title`)} />
      {sections.map((section) => (
        <Section key={section.heading} label={section.heading}>
          <p style={styles.body}>{section.body}</p>
        </Section>
      ))}
    </PageContainer>
  )
}

export default LegalScreen
