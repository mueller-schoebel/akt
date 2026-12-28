/**
 * OverwriteConfirmModal.test.tsx
 * Tests the help text explaining the consequences of re-running the draw.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'
import { OverwriteConfirmModal } from './OverwriteConfirmModal'

describe('OverwriteConfirmModal', () => {
  it('explains that re-running the draw discards previous assignments', async () => {
    render(
      <OverwriteConfirmModal open executing={false} onOk={vi.fn()} onCancel={vi.fn()} t={i18n.t} />
    )
    await userEvent.hover(screen.getByRole('button', { name: 'Hilfe' }))
    await waitFor(() =>
      expect(
        screen
          .getAllByRole('tooltip')
          .some((tip) => tip.textContent?.includes(i18n.t('help.draw.reexecute')))
      ).toBe(true)
    )
  })
})
