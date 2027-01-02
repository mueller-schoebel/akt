import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { UserFilters } from './UserFilters'

describe('UserFilters', () => {
  it('names both filters', () => {
    render(
      <UserFilters
        roleFilter={undefined}
        activeFilter={undefined}
        onRoleChange={vi.fn()}
        onActiveChange={vi.fn()}
        t={i18n.getFixedT('de', 'shared')}
      />
    )

    expect(screen.getByRole('combobox', { name: 'Nach Rolle filtern' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Nach Status filtern' })).toBeInTheDocument()
  })
})
