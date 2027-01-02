import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import type { RetentionPreview } from '@shared/types/organization'

/** Props of {@link RetentionEffect}. */
interface RetentionEffectProps {
  /** Effect of the new periods as reported by the backend. */
  preview: RetentionPreview
  /** How many people are due; the wording differs per screen. */
  children: ReactNode
}

/**
 * Body of the confirmation for a shorter retention period: which period changes
 * and how, who is due at the next daily run, and what that run removes.
 * @param props - Component props.
 * @param props.preview - Effect of the new periods.
 * @param props.children - Text with the number of people due.
 * @returns The dialog content.
 */
export function RetentionEffect({ preview, children }: RetentionEffectProps) {
  const { t } = useTranslation('shared')
  return (
    <>
      {preview.periods.map(({ group, old_months, new_months }) => (
        <p key={group}>
          <strong>
            {t(
              old_months === 0
                ? 'settings.retention.confirm_from_never'
                : 'settings.retention.confirm_from',
              {
                group: t(`settings.retention.${group}_label`),
                old: old_months,
                new: new_months,
              }
            )}
          </strong>
        </p>
      ))}
      <p>{children}</p>
      <p>
        {t('settings.retention.confirm_additional', {
          customers: preview.additional_customers,
          donors: preview.additional_donors,
        })}
      </p>
      <p>{t('settings.retention.confirm_note')}</p>
    </>
  )
}
