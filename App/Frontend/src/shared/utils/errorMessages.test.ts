import { describe, expect, it } from 'vitest'
import '@shared/i18n/i18n'
import { ApiError } from '@shared/types'
import { translateApiError } from './errorMessages'

describe('translateApiError', () => {
  it('translates the re-auth rate-limit code (#868)', () => {
    const error = new ApiError('Too many attempts', '429', {}, 'auth.rate_limited')

    expect(translateApiError(error, 'Fallback')).toBe(
      'Zu viele Versuche. Bitte warten Sie einige Minuten und versuchen Sie es dann erneut.'
    )
  })

  it('names the donors without a common day, with a placeholder if none are sent (#47)', () => {
    const code = 'draw.donator_no_common_day'
    const named = new ApiError('x', '400', { fields: { donators: 'Müller & Co' } }, code)
    expect(translateApiError(named, 'Fallback')).toContain('Betroffen: Müller & Co.')
    const unnamed = new ApiError('x', '400', {}, code)
    expect(translateApiError(unnamed, 'Fallback')).toContain('Betroffen: mindestens ein Spender.')
  })

  it('translates the re-auth error codes (#868)', () => {
    expect(
      translateApiError(new ApiError('x', '400', {}, 'auth.reauth_required'), 'Fallback')
    ).toBe('Bitte bestätigen Sie diese Aktion mit Ihrem aktuellen Passwort.')
    expect(
      translateApiError(new ApiError('x', '403', {}, 'auth.reauth_invalid'), 'Fallback')
    ).toBe('Das aktuelle Passwort ist falsch.')
  })

  it('translates the request-body size error code (#994)', () => {
    const error = new ApiError('Too large', '413', {}, 'request.too_large')

    expect(translateApiError(error, 'Fallback')).toBe(
      'Die Datei oder Anfrage ist zu groß. Bitte wählen Sie eine kleinere Datei.'
    )
  })

  it('maps a 413 without error code (proxy limit) to the same message (#994)', () => {
    const error = new ApiError('Request Entity Too Large', '413')

    expect(translateApiError(error, 'Fallback')).toBe(
      'Die Datei oder Anfrage ist zu groß. Bitte wählen Sie eine kleinere Datei.'
    )
  })
})
