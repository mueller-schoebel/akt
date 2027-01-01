/**
 * DonatorForm.singleDay.test.tsx
 * Coverage for the "draw all prizes of this donor on one day" switch (#47).
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { DonatorForm } from './DonatorForm'
import type { Donator } from '@shared/types/donator'

const LABEL = 'Alle Preise dieses Spenders an einem Tag verlosen'
const REMOVE_NOTICE = /Block-Zuweisungen der Preise dieses Spenders werden/
const REDRAW_NOTICE = /gilt der aktuelle Schalter, und gespeicherte Block-Zuweisungen/

const donator: Donator = {
  id: 1,
  name: 'Test Donator',
  has_logo: false,
  raffle_items_on_single_day: false,
  created_at: '',
  updated_at: '',
}

const renderForm = (value: Donator | undefined, onSuccess = vi.fn()) => {
  render(
    <App>
      <DonatorForm donator={value} onSuccess={onSuccess} onCancel={vi.fn()} />
    </App>
  )
  return onSuccess
}

const mockDetail = (removable: number) =>
  server.use(
    http.get('*/api/donators/1', () =>
      HttpResponse.json({ ...donator, removable_block_assignments: removable })
    )
  )

const mockUpdate = (removed: number) => {
  const bodies: Record<string, unknown>[] = []
  server.use(
    http.put('*/api/donators/1', async ({ request }) => {
      bodies.push((await request.json()) as Record<string, unknown>)
      return HttpResponse.json({ ...donator, ...bodies[0], removed_block_assignments: removed })
    })
  )
  return bodies
}

describe('DonatorForm single-day switch', () => {
  it('is off by default, explained, and sent when creating', async () => {
    let body: Record<string, unknown> | null = null
    server.use(
      http.post('*/api/donators', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...donator, ...body }, { status: 201 })
      })
    )
    const onSuccess = renderForm(undefined)
    const toggle = screen.getByRole('switch', { name: LABEL })
    expect(toggle).not.toBeChecked()
    expect(screen.getByText(/Jede Einheit erhält ihre eigene Gewinnzahl/)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Bakery' } })
    fireEvent.click(toggle)
    fireEvent.click(screen.getByRole('button', { name: /Erstellen/ }))
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
    expect(body).toMatchObject({ raffle_items_on_single_day: true })
    // A new donor has no prizes yet, so nothing can be removed or drawn again.
    expect(screen.queryByText(REDRAW_NOTICE)).not.toBeInTheDocument()
    expect(screen.queryByText(REMOVE_NOTICE)).not.toBeInTheDocument()
  })

  it('shows the number before saving and reports the removed assignments', async () => {
    mockDetail(3)
    const bodies = mockUpdate(3)
    const onSuccess = renderForm(donator)
    expect(screen.queryByText(REMOVE_NOTICE)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('switch', { name: LABEL }))
    expect(await screen.findByText(/^3 Block-Zuweisungen der Preise/)).toBeInTheDocument()
    expect(screen.getByText(REDRAW_NOTICE)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    expect(await screen.findByText('3 Block-Zuweisungen wurden entfernt')).toBeInTheDocument()
    expect(bodies[0]).toMatchObject({ raffle_items_on_single_day: true })
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
  })

  it('shows no removal notice if there is nothing to remove', async () => {
    mockDetail(0)
    renderForm(donator)
    fireEvent.click(screen.getByRole('switch', { name: LABEL }))
    await waitFor(() => expect(screen.queryByText(REMOVE_NOTICE)).not.toBeInTheDocument())
    expect(screen.getByText(REDRAW_NOTICE)).toBeInTheDocument()
  })

  it('warns without a number if it cannot be loaded', async () => {
    server.use(http.get('*/api/donators/1', () => new HttpResponse(null, { status: 403 })))
    renderForm(donator)
    fireEvent.click(screen.getByRole('switch', { name: LABEL }))
    expect(await screen.findByText(/^Bestehende Block-Zuweisungen/)).toBeInTheDocument()
  })

  it.each([false, true])('does not send the switch when unchanged (%s)', async (saved) => {
    const bodies = mockUpdate(0)
    mockDetail(0)
    const onSuccess = renderForm({ ...donator, raffle_items_on_single_day: saved })
    const toggle = screen.getByRole('switch', { name: LABEL })
    fireEvent.click(toggle)
    fireEvent.click(toggle)
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Renamed' } })
    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
    expect(bodies[0]).toMatchObject({ name: 'Renamed' })
    expect(bodies[0]).not.toHaveProperty('raffle_items_on_single_day')
  })

  it('pre-fills the switch, and switching off sends false without a notice', async () => {
    const bodies = mockUpdate(0)
    const onSuccess = renderForm({ ...donator, raffle_items_on_single_day: true })
    const toggle = screen.getByRole('switch', { name: LABEL })
    expect(toggle).toBeChecked()
    expect(screen.queryByText(REMOVE_NOTICE)).not.toBeInTheDocument()
    fireEvent.click(toggle)
    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    await waitFor(() => expect(onSuccess).toHaveBeenCalled())
    expect(bodies[0]).toMatchObject({ raffle_items_on_single_day: false })
    expect(screen.queryByText(/Block-Zuweisungen wurden entfernt/)).not.toBeInTheDocument()
  })

  it('translates the error when the prizes share no day', async () => {
    mockDetail(0)
    server.use(
      http.put('*/api/donators/1', () =>
        HttpResponse.json(
          { error: 'raw', message: 'raw', error_code: 'donator.single_day_no_common_day' },
          { status: 400 }
        )
      )
    )
    const onSuccess = renderForm(donator)
    fireEvent.click(screen.getByRole('switch', { name: LABEL }))
    fireEvent.click(screen.getByRole('button', { name: /Aktualisieren/ }))
    expect(
      await screen.findByText(/keinen gemeinsamen Tag.*zuerst die Zeiträume erweitern/)
    ).toBeInTheDocument()
    expect(onSuccess).not.toHaveBeenCalled()
  })
})
