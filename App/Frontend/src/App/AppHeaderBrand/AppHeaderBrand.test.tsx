import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ThemeProvider } from '@shared/context/ThemeContext'
import { AppHeaderBrand } from './AppHeaderBrand'

const COMPANY_NAME = 'Müller & Schoebel Digital Partner GbR'
const APP_TITLE = 'AdventskalenderTombola'

function renderBrand(props: { showVersion: boolean; compact?: boolean; showTitle?: boolean }) {
  return render(
    <ThemeProvider>
      <AppHeaderBrand {...props} />
    </ThemeProvider>
  )
}

describe('AppHeaderBrand', () => {
  it.each([false, true])('renders the logo as a block so no baseline gap shifts it (compact=%s)', (compact) => {
    renderBrand({ showVersion: !compact, compact })
    const logo = screen.getByRole('img')
    // An inline <img> sits on the text baseline and leaves a descender gap that pushes it above
    // the vertical centre of the brand row. display:block keeps the logo exactly as tall as its box.
    expect(logo).toHaveStyle({ display: 'block' })
    expect(logo.style.marginTop).toBe('')
  })

  it.each([false, true])('lays the brand row out as a flex box so no line box offsets it (compact=%s)', (compact) => {
    const { container } = renderBrand({ showVersion: !compact, compact })
    // The row is an inline-flex element. Inside a block container it sits on a line box with a
    // strut, which pushes it above the centre of the header. A flex wrapper removes that line box.
    expect(container.firstElementChild).toHaveStyle({ display: 'flex' })
  })

  it('anchors the company line under the title text, outside the centred brand row', () => {
    renderBrand({ showVersion: true })
    const title = screen.getByRole('heading', { level: 3 })
    const company = screen.getByText(COMPANY_NAME)
    // Absolute positioning keeps the company line out of flow, so the logo and title row stays
    // centred in the header whether or not the line is shown.
    expect(company).toHaveStyle({ position: 'absolute' })
    // It is positioned against the title's own block, so it lines up with the title text.
    expect(title.parentElement).toContainElement(company)
    expect(title.parentElement).toHaveStyle({ position: 'relative' })
  })

  it('omits the company line on mobile', () => {
    renderBrand({ showVersion: false, compact: true })
    expect(screen.queryByText(COMPANY_NAME)).not.toBeInTheDocument()
    expect(screen.getByText(APP_TITLE, { exact: false })).toBeInTheDocument()
  })

  it('drops the title on narrow phones and names the logo after the app instead', () => {
    renderBrand({ showVersion: false, compact: true, showTitle: false })
    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
    expect(screen.getByRole('img', { name: APP_TITLE })).toBeInTheDocument()
  })
})
