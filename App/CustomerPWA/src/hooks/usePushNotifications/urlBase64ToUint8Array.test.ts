/**
 * urlBase64ToUint8Array unit tests.
 */

import { describe, it, expect } from 'vitest'
import { urlBase64ToUint8Array } from './urlBase64ToUint8Array'

describe('urlBase64ToUint8Array', () => {
  it('decodes a base64url string without padding', () => {
    // "hello" -> base64 "aGVsbG8=" -> base64url "aGVsbG8"
    const result = urlBase64ToUint8Array('aGVsbG8')

    expect(Array.from(result)).toEqual([104, 101, 108, 108, 111])
  })

  it('decodes base64url-specific characters (- and _)', () => {
    // bytes [0xfb, 0xff] -> base64 "+/8=" -> base64url "-_8"
    const result = urlBase64ToUint8Array('-_8')

    expect(Array.from(result)).toEqual([0xfb, 0xff])
  })

  it('returns an empty array for an empty string', () => {
    const result = urlBase64ToUint8Array('')

    expect(result.length).toBe(0)
  })
})
