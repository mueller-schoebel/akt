import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, act } from '@testing-library/react'
import { EntityListHeader } from './EntityListHeader'

const t = (key: string) => key

describe('EntityListHeader', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('does not search on every keystroke, only after the debounce delay', () => {
    const handleSearch = vi.fn()
    render(
      <EntityListHeader
        title="Items"
        entityNameSingular="Item"
        handleCreate={vi.fn()}
        handleSearch={handleSearch}
        t={t}
      />
    )

    const input = screen.getByRole('searchbox')
    fireEvent.change(input, { target: { value: 't' } })
    fireEvent.change(input, { target: { value: 'te' } })
    fireEvent.change(input, { target: { value: 'test' } })

    expect(handleSearch).not.toHaveBeenCalled()

    act(() => {
      vi.advanceTimersByTime(400)
    })

    expect(handleSearch).toHaveBeenCalledTimes(1)
    expect(handleSearch).toHaveBeenCalledWith('test')
  })

  it('searches immediately on Enter, without waiting for the debounce delay', () => {
    const handleSearch = vi.fn()
    render(
      <EntityListHeader
        title="Items"
        entityNameSingular="Item"
        handleCreate={vi.fn()}
        handleSearch={handleSearch}
        t={t}
      />
    )

    const input = screen.getByRole('searchbox')
    fireEvent.change(input, { target: { value: 'test' } })
    fireEvent.keyDown(input, { key: 'Enter', code: 'Enter' })

    expect(handleSearch).toHaveBeenCalled()
    expect(handleSearch.mock.calls[0][0]).toBe('test')
  })

  it('does not call handleSearch on mount', () => {
    const handleSearch = vi.fn()
    render(
      <EntityListHeader
        title="Items"
        entityNameSingular="Item"
        handleCreate={vi.fn()}
        handleSearch={handleSearch}
        t={t}
      />
    )

    act(() => {
      vi.advanceTimersByTime(400)
    })

    expect(handleSearch).not.toHaveBeenCalled()
  })
})
