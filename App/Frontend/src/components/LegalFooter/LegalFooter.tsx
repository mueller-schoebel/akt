/**
 * LegalFooter Component
 *
 * Persistent Impressum/Datenschutz links (DSGVO-13-01, Art. 13 DSGVO
 * transparency requirement) for the admin dashboard, which has no
 * client-side router to give these dedicated URLs — clicking either link
 * opens the document in a modal instead.
 */

import { App, Layout, Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'

const { Footer } = Layout
const { Link, Title, Paragraph } = Typography

/** One heading + body section of a legal document. */
interface LegalSection {
  heading: string
  body: string
}

/**
 * Renders the persistent Impressum/Datenschutz footer links.
 * @returns The footer markup.
 */
export function LegalFooter() {
  const { t } = useTranslation('shared')
  // Hook-based modal (not the static `Modal.info`) so the dialog gets the active theme (#866).
  const { modal } = App.useApp()

  /**
   * Opens the given legal document in a modal.
   * @param document - Which document to show.
   */
  const openLegalModal = (document: 'impressum' | 'datenschutz') => {
    const sections = t(`legal.${document}Sections`, { returnObjects: true }) as LegalSection[]
    modal.info({
      title: t(`legal.${document}Title`),
      width: 640,
      content: (
        <>
          {sections.map((section) => (
            <div key={section.heading}>
              <Title level={5}>{section.heading}</Title>
              <Paragraph style={{ whiteSpace: 'pre-line' }}>{section.body}</Paragraph>
            </div>
          ))}
        </>
      ),
    })
  }

  return (
    <Footer style={{ textAlign: 'center' }}>
      <Space separator="·">
        <Link onClick={() => openLegalModal('impressum')}>{t('legal.impressumLink')}</Link>
        <Link onClick={() => openLegalModal('datenschutz')}>{t('legal.datenschutzLink')}</Link>
      </Space>
    </Footer>
  )
}

export default LegalFooter
